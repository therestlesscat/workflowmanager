"""
Database Provider - MongoDB event store for workflow state.

Uses event sourcing pattern:
- All state changes are stored as immutable events
- Current state is derived by replaying events
- Full audit trail and ability to replay/debug
"""

from datetime import datetime
from typing import Dict, Any, List, Optional, Tuple, Union
from enum import Enum
import uuid

from pymongo import MongoClient, ASCENDING, DESCENDING
from pymongo.database import Database
from pymongo.collection import Collection

# Import mixins for history, migrations, and config
from .database_history import DatabaseHistoryMixin
from .database_migrations import DatabaseMigrationsMixin
from .database_config import DatabaseConfigMixin

# Try Python's uuid.uuid7() first (3.14+), fall back to uuid6 package
if hasattr(uuid, "uuid7"):
    _uuid7_func = uuid.uuid7
else:
    import uuid6

    _uuid7_func = uuid6.uuid7


def uuid7_str() -> str:
    """
    Generate a UUID v7 string (time-sortable UUID).

    Uses Python's uuid.uuid7() if available (3.14+),
    otherwise falls back to the uuid6 package.

    Returns a 32-character hex string (no hyphens).
    """
    return _uuid7_func().hex


class DbEventType(str, Enum):
    """Types of events stored in the database (for audit/replay purposes)"""

    # Workflow lifecycle
    WORKFLOW_CREATED = "workflow_created"
    WORKFLOW_RESUMED = "workflow_resumed"
    WORKFLOW_COMPLETED = "workflow_completed"
    WORKFLOW_ERROR = "workflow_error"
    WORKFLOW_RECOVERED = "workflow_recovered"

    # Step/Module execution
    STEP_STARTED = "step_started"
    STEP_COMPLETED = "step_completed"
    MODULE_STARTED = "module_started"
    MODULE_COMPLETED = "module_completed"
    MODULE_ERROR = "module_error"

    # User interactions
    INTERACTION_REQUESTED = "interaction_requested"
    INTERACTION_RESPONSE = "interaction_response"

    # Retry / Jump
    RETRY_REQUESTED = "retry_requested"
    JUMP_REQUESTED = "jump_requested"

    # Data events
    OUTPUT_STORED = "output_stored"


class DatabaseProvider(
    DatabaseHistoryMixin, DatabaseMigrationsMixin, DatabaseConfigMixin
):
    """
    MongoDB-based event store for workflow state.

    Collections:
    - users: User accounts for multi-tenant support
    - workflow_runs: Workflow execution instances (id, status, version tracking)
    - workflow_templates: Stable identity for workflow types (scoped to user)
    - workflow_versions: Content-hashed workflow definitions
    - workflow_files: All ws/ folder files (API logs, outputs)
    - branches: Branch metadata for retry/jump
    - events: Immutable event log with branch_id and version_id
    - tokens: Token usage per API call
    - option_usage: Option selection history
    - keyword_history: Keyword usage tracking
    - config: Application configuration
    """

    def __init__(
        self,
        connection_string: str = "mongodb://localhost:27017",
        database_name: str = "workflow_db",
    ):
        self.client = MongoClient(
            connection_string,
            serverSelectionTimeoutMS=5000,  # 5s to find a server
            connectTimeoutMS=5000,  # 5s to establish connection
            socketTimeoutMS=10000,  # 10s for operations
        )
        self.db: Database = self.client[database_name]

        # User management
        self.users: Collection = self.db.users
        self.access_keys: Collection = self.db.access_keys
        self.refresh_tokens: Collection = self.db.refresh_tokens

        # Core collections
        self.workflow_runs: Collection = self.db.workflow_runs
        self.branches: Collection = self.db.branches
        self.events: Collection = self.db.events
        self.tokens: Collection = self.db.tokens

        # Workflow definition collections
        self.workflow_templates: Collection = self.db.workflow_templates
        self.workflow_versions: Collection = self.db.workflow_versions
        self.workflow_files: Collection = (
            self.db.workflow_files
        )  # Stores ws/ folder files

        # History collections
        self.option_usage: Collection = self.db.option_usage
        self.keyword_history: Collection = self.db.keyword_history
        self.config: Collection = self.db.config

        # Resolution collections (execution groups feature)
        self.workflow_resolutions: Collection = self.db.workflow_resolutions
        self.workflow_run_resolutions: Collection = self.db.workflow_run_resolutions

        # Run migrations (creates schema, indexes, handles cleanup)
        self._run_migrations()

    def _run_migrations(self):
        """
        Run database migrations on startup.

        Migrations are stored in the migrations/ folder as individual Python files
        (m_0.py, m_1.py, etc.). Each migration is applied once and recorded in
        the schema_migrations collection.

        This method is idempotent - safe to run multiple times.
        """
        import logging
        from .migrations import run_migrations

        logger = logging.getLogger("workflow.db.migrations")

        try:
            stats = run_migrations(self.db)
            if stats["applied"]:
                logger.info(f"Applied migrations: {stats['applied']}")
            if stats["already_applied"]:
                logger.debug(f"Already applied: {stats['already_applied']}")
        except Exception as e:
            logger.error(f"Migration failed: {e}")
            raise

    # =========================================================================
    # User Management
    # =========================================================================

    def get_or_create_user(self, username: str, email: str = None) -> str:
        """
        Get existing user or create new one.

        Args:
            username: Unique username
            email: Optional email address

        Returns:
            user_id
        """
        existing = self.users.find_one({"username": username})
        if existing:
            return existing["user_id"]

        user_id = f"usr_{uuid.uuid4().hex[:12]}"
        self.users.insert_one(
            {
                "user_id": user_id,
                "username": username,
                "email": email,
                "created_at": datetime.utcnow(),
                "updated_at": datetime.utcnow(),
            }
        )
        return user_id

    def get_user(self, user_id: str) -> Optional[Dict[str, Any]]:
        """Get user by ID."""
        return self.users.find_one({"user_id": user_id})

    def get_user_by_username(self, username: str) -> Optional[Dict[str, Any]]:
        """Get user by username."""
        return self.users.find_one({"username": username})

    def get_user_by_access_key(self, access_key: str) -> Optional[Dict[str, Any]]:
        """
        Get user by access key.

        Args:
            access_key: The access key

        Returns:
            User document or None if not found/inactive
        """
        # Find the access key
        key_doc = self.access_keys.find_one(
            {"access_key": access_key, "is_active": True}
        )
        if not key_doc:
            return None

        # Update last_used_at
        self.access_keys.update_one(
            {"access_key_id": key_doc["access_key_id"]},
            {"$set": {"last_used_at": datetime.utcnow()}},
        )

        # Get the user
        return self.users.find_one({"user_id": key_doc["user_id"]})

    # =========================================================================
    # Access Key Management
    # =========================================================================

    def create_access_key(
        self, user_id: str, name: str = "default", expires_at: datetime = None
    ) -> Dict[str, Any]:
        """
        Create a new access key for a user.

        Args:
            user_id: User ID
            name: Optional name/description for the key
            expires_at: Optional expiration datetime

        Returns:
            Access key document (includes the key value)
        """
        import secrets

        access_key_id = f"key_{uuid.uuid4().hex[:12]}"
        access_key = f"wfk_{secrets.token_urlsafe(32)}"

        doc = {
            "access_key_id": access_key_id,
            "user_id": user_id,
            "access_key": access_key,
            "name": name,
            "is_active": True,
            "created_at": datetime.utcnow(),
            "last_used_at": None,
            "expires_at": expires_at,
        }
        self.access_keys.insert_one(doc)
        return doc

    def get_user_access_keys(
        self, user_id: str, include_inactive: bool = False
    ) -> List[Dict[str, Any]]:
        """Get all access keys for a user."""
        query = {"user_id": user_id}
        if not include_inactive:
            query["is_active"] = True
        return list(
            self.access_keys.find(query, {"access_key": 0})
        )  # Don't return actual key

    def revoke_access_key(self, access_key_id: str) -> bool:
        """Revoke an access key."""
        result = self.access_keys.update_one(
            {"access_key_id": access_key_id},
            {"$set": {"is_active": False, "revoked_at": datetime.utcnow()}},
        )
        return result.modified_count > 0

    def get_access_key(self, access_key_id: str) -> Optional[Dict[str, Any]]:
        """Get access key by ID (without the actual key value)."""
        return self.access_keys.find_one(
            {"access_key_id": access_key_id}, {"access_key": 0}
        )

    # =========================================================================
    # Refresh Token Management (Web Sessions)
    # =========================================================================

    def store_refresh_token(
        self,
        token_id: str,
        user_id: str,
        token_hash: str,
        expires_at: datetime,
        user_agent: str = None,
        ip_address: str = None,
    ) -> Dict[str, Any]:
        """
        Store a refresh token in the database.

        Args:
            token_id: Unique identifier for this token (from JWT)
            user_id: User this token belongs to
            token_hash: SHA256 hash of the token (not plaintext)
            expires_at: When the token expires
            user_agent: Optional browser/client info
            ip_address: Optional client IP

        Returns:
            The stored document
        """
        doc = {
            "token_id": token_id,
            "user_id": user_id,
            "token_hash": token_hash,
            "expires_at": expires_at,
            "created_at": datetime.utcnow(),
            "last_used_at": datetime.utcnow(),
            "revoked_at": None,
            "user_agent": user_agent,
            "ip_address": ip_address,
        }
        self.refresh_tokens.insert_one(doc)
        return doc

    def get_refresh_token(self, token_id: str) -> Optional[Dict[str, Any]]:
        """
        Get a refresh token by its ID.

        Only returns active (non-revoked, non-expired) tokens.

        Args:
            token_id: The token ID from the JWT

        Returns:
            Token document or None
        """
        return self.refresh_tokens.find_one(
            {
                "token_id": token_id,
                "revoked_at": None,
                "expires_at": {"$gt": datetime.utcnow()},
            }
        )

    def update_refresh_token_usage(self, token_id: str) -> bool:
        """Update the last_used_at timestamp for a refresh token."""
        result = self.refresh_tokens.update_one(
            {"token_id": token_id}, {"$set": {"last_used_at": datetime.utcnow()}}
        )
        return result.modified_count > 0

    def revoke_refresh_token(self, token_id: str) -> bool:
        """
        Revoke a refresh token (logout).

        Args:
            token_id: The token ID to revoke

        Returns:
            True if token was revoked, False if not found
        """
        result = self.refresh_tokens.update_one(
            {"token_id": token_id}, {"$set": {"revoked_at": datetime.utcnow()}}
        )
        return result.modified_count > 0

    def revoke_all_user_refresh_tokens(self, user_id: str) -> int:
        """
        Revoke all refresh tokens for a user (logout everywhere).

        Args:
            user_id: The user ID

        Returns:
            Number of tokens revoked
        """
        result = self.refresh_tokens.update_many(
            {"user_id": user_id, "revoked_at": None},
            {"$set": {"revoked_at": datetime.utcnow()}},
        )
        return result.modified_count

    def get_user_active_sessions(self, user_id: str) -> List[Dict[str, Any]]:
        """
        Get all active sessions for a user.

        Args:
            user_id: The user ID

        Returns:
            List of active session info (without token hashes)
        """
        return list(
            self.refresh_tokens.find(
                {
                    "user_id": user_id,
                    "revoked_at": None,
                    "expires_at": {"$gt": datetime.utcnow()},
                },
                {"token_hash": 0},  # Don't return hash
            )
        )

    # =========================================================================
    # Workflow Management
    # =========================================================================

    def get_or_create_workflow(
        self,
        project_name: str,
        user_id: str,
        workflow_template_name: str,
        content_hash: str = None,
        resolved_workflow: Dict[str, Any] = None,
    ) -> tuple[str, bool, str, bool]:
        """
        Get existing workflow for project or create new one.

        Args:
            project_name: User-provided project identifier (unique within user + template scope)
            user_id: User ID (required)
            workflow_template_name: The workflow_id from workflow JSON (e.g., 'oms_video_generation')
            content_hash: SHA256 hash of workflow content (for version tracking)
            resolved_workflow: Fully resolved workflow JSON (all $refs expanded)

        Returns:
            Tuple of (workflow_run_id, is_new, workflow_template_id, version_changed)
            - version_changed: True if an existing workflow's version was updated

        Note: Unique key is (user_id, workflow_template_name, project_name)
        """
        # Try to find existing workflow for this user + template + project
        existing = self.workflow_runs.find_one(
            {
                "user_id": user_id,
                "workflow_template_name": workflow_template_name,
                "project_name": project_name,
                "status": {"$nin": ["completed", "error"]},  # Only active workflows
            }
        )

        import logging

        logger = logging.getLogger(__name__)

        template_id = None
        version_id = None
        version_changed = False

        if existing:
            old_version_id = existing.get("current_workflow_version_id")

            # Get or create version and resolutions if we have content hash
            if content_hash:
                version_id, template_id, is_new_version = (
                    self.process_and_store_workflow_resolutions(
                        resolved_workflow=resolved_workflow or {},
                        content_hash=content_hash,
                        source_type="json",
                        workflow_template_name=workflow_template_name,
                        user_id=user_id,
                    )
                )

                # Check if version changed
                version_changed = old_version_id != version_id

                self.workflow_runs.update_one(
                    {"workflow_run_id": existing["workflow_run_id"]},
                    {"$set": {"current_workflow_version_id": version_id}},
                )
                logger.info(
                    f"[DB] get_or_create_workflow: existing workflow={existing['workflow_run_id']}, version_id={version_id}, version_changed={version_changed}"
                )
            return existing["workflow_run_id"], False, template_id, version_changed

        # Get or create workflow version and resolutions (which also creates template if needed)
        if content_hash:
            version_id, template_id, is_new_version = (
                self.process_and_store_workflow_resolutions(
                    resolved_workflow=resolved_workflow or {},
                    content_hash=content_hash,
                    source_type="json",
                    workflow_template_name=workflow_template_name,
                    user_id=user_id,
                )
            )

        # Create new workflow run with root branch
        workflow_run_id = f"wf_{uuid.uuid4().hex[:12]}"
        branch_id = f"br_{uuid7_str()}"

        # Create root branch first with lineage containing just itself
        self.branches.insert_one(
            {
                "branch_id": branch_id,
                "workflow_run_id": workflow_run_id,
                "lineage": [{"branch_id": branch_id, "cutoff_event_id": None}],
                "created_at": datetime.utcnow(),
            }
        )

        # Create workflow run with version tracking
        self.workflow_runs.insert_one(
            {
                "workflow_run_id": workflow_run_id,
                "user_id": user_id,
                "project_name": project_name,
                "workflow_template_name": workflow_template_name,
                "workflow_template_id": template_id,
                "initial_workflow_version_id": version_id,
                "current_workflow_version_id": version_id,
                "current_branch_id": branch_id,
                "status": "created",
                "created_at": datetime.utcnow(),
                "updated_at": datetime.utcnow(),
            }
        )
        logger.info(
            f"[DB] get_or_create_workflow: new workflow={workflow_run_id}, branch={branch_id}, version_id={version_id}"
        )

        # Store creation event
        self.store_event(
            workflow_run_id=workflow_run_id,
            event_type=DbEventType.WORKFLOW_CREATED,
            data={
                "project_name": project_name,
                "workflow_template_name": workflow_template_name,
                "user_id": user_id,
            },
            workflow_version_id=version_id,
        )

        return (
            workflow_run_id,
            True,
            template_id,
            False,
        )  # New workflow, no version change

    def get_workflow(self, workflow_run_id: str) -> Optional[Dict[str, Any]]:
        """Get workflow metadata by ID"""
        return self.workflow_runs.find_one({"workflow_run_id": workflow_run_id})

    def workflow_run_exists(
        self, user_id: str, workflow_run_id: str
    ) -> Tuple[bool, bool]:
        """
        Check if workflow run exists and if user owns it.

        Returns:
            Tuple of (user_owns_workflow, workflow_exists)
            - (True, True): Workflow exists and user owns it
            - (False, True): Workflow exists but user doesn't own it
            - (False, False): Workflow doesn't exist
        """
        workflow = self.workflow_runs.find_one(
            {"workflow_run_id": workflow_run_id},
            {"user_id": 1},  # Only fetch user_id field
        )
        if not workflow:
            return (False, False)
        return (workflow.get("user_id") == user_id, True)

    def get_workflow_by_project(
        self, user_id: str, project_name: str, workflow_template_name: str
    ) -> Optional[Dict[str, Any]]:
        """Get active workflow for user + project + template"""
        return self.workflow_runs.find_one(
            {
                "user_id": user_id,
                "project_name": project_name,
                "workflow_template_name": workflow_template_name,
                "status": {"$nin": ["completed", "error"]},
            }
        )

    def update_workflow_status(
        self,
        workflow_run_id: str,
        status: str,
        current_step: str = None,
        current_step_name: str = None,
        current_module: str = None,
    ):
        """Update workflow status"""
        import logging

        logger = logging.getLogger(__name__)

        update = {"status": status, "updated_at": datetime.utcnow()}
        if current_step:
            update["current_step"] = current_step
        if current_step_name:
            update["current_step_name"] = current_step_name
        if current_module:
            update["current_module"] = current_module

        # Set completed_at timestamp only when workflow completes successfully
        if status == "completed":
            update["completed_at"] = datetime.utcnow()

        logger.info(
            f"[DB] update_workflow_status: workflow={workflow_run_id}, status={status}, update={update}"
        )

        result = self.workflow_runs.update_one(
            {"workflow_run_id": workflow_run_id}, {"$set": update}
        )

        logger.info(
            f"[DB] update_workflow_status result: matched={result.matched_count}, modified={result.modified_count}"
        )

    # =========================================================================
    # Event Storage
    # =========================================================================

    def store_event(
        self,
        workflow_run_id: str,
        event_type: DbEventType,
        data: Dict[str, Any] = None,
        step_id: str = None,
        module_name: str = None,
        branch_id: str = None,
        workflow_version_id: str = None,
    ) -> str:
        """
        Store an immutable event.

        Args:
            workflow_run_id: Workflow ID
            event_type: Type of event
            data: Event data
            step_id: Step identifier
            module_name: Module name
            branch_id: Branch ID (if None, uses workflow's current_branch_id)
            workflow_version_id: Version ID (if None, uses workflow's current_workflow_version_id or initial_workflow_version_id)

        Returns:
            Event ID (UUID v7 for time-sortability)
        """
        # Use UUID v7 for time-sortable event IDs
        event_id = f"evt_{uuid7_str()}"

        # Get branch_id and version_id from workflow if not provided
        workflow = None
        if branch_id is None or workflow_version_id is None:
            workflow = self.get_workflow(workflow_run_id)

        if branch_id is None:
            branch_id = workflow.get("current_branch_id") if workflow else None

        if workflow_version_id is None:
            workflow_version_id = (
                (
                    workflow.get("current_workflow_version_id")
                    or workflow.get("initial_workflow_version_id")
                )
                if workflow
                else None
            )

        event = {
            "event_id": event_id,
            "workflow_run_id": workflow_run_id,
            "branch_id": branch_id,
            "workflow_version_id": workflow_version_id,
            "event_type": (
                event_type.value if isinstance(event_type, DbEventType) else event_type
            ),
            "timestamp": datetime.utcnow(),
            "data": data or {},
        }

        if step_id:
            event["step_id"] = step_id
        if module_name:
            event["module_name"] = module_name

        self.events.insert_one(event)
        return event_id

    def get_events(
        self,
        workflow_run_id: str,
        event_type: DbEventType = None,
        module_name: str = None,
        step_id: str = None,
        since: datetime = None,
        limit: int = None,
    ) -> List[Dict[str, Any]]:
        """
        Query events with filters.
        """
        query = {"workflow_run_id": workflow_run_id}

        if event_type:
            query["event_type"] = (
                event_type.value if isinstance(event_type, DbEventType) else event_type
            )
        if module_name:
            query["module_name"] = module_name
        if step_id:
            query["step_id"] = step_id
        if since:
            query["timestamp"] = {"$gt": since}

        cursor = self.events.find(query).sort("timestamp", ASCENDING)

        if limit:
            cursor = cursor.limit(limit)

        return list(cursor)

    def get_latest_event(
        self,
        workflow_run_id: str,
        event_type: DbEventType = None,
        module_name: str = None,
    ) -> Optional[Dict[str, Any]]:
        """Get the most recent event matching criteria"""
        query = {"workflow_run_id": workflow_run_id}

        if event_type:
            query["event_type"] = (
                event_type.value if isinstance(event_type, DbEventType) else event_type
            )
        if module_name:
            query["module_name"] = module_name

        return self.events.find_one(query, sort=[("timestamp", DESCENDING)])

    # =========================================================================
    # Branch Operations
    # =========================================================================

    def get_branch(self, branch_id: str) -> Optional[Dict[str, Any]]:
        """Get branch by ID."""
        return self.branches.find_one({"branch_id": branch_id})

    def get_current_branch_id(self, workflow_run_id: str) -> Optional[str]:
        """Get the current branch ID for a workflow."""
        workflow = self.get_workflow(workflow_run_id)
        return workflow.get("current_branch_id") if workflow else None

    def get_branch_lineage(
        self, workflow_run_id: str, branch_id: str
    ) -> List[Tuple[str, Optional[str]]]:
        """
        Get branch lineage from root to specified branch.

        Returns list of (branch_id, cutoff_event_id) tuples from root to current.
        The cutoff_event_id indicates the last event to include from that branch.
        None means include all events (current branch has no cutoff).

        This is now a single query - lineage is stored directly in the branch document.
        """
        branch = self.get_branch(branch_id)
        if not branch:
            return []

        # Use stored lineage if available (new format)
        if "lineage" in branch:
            return [
                (entry["branch_id"], entry.get("cutoff_event_id"))
                for entry in branch["lineage"]
            ]

        # Fallback for old format branches (recursive lookup)
        # This path will be removed after migration
        lineage = []
        current = branch
        while current:
            lineage.append(current)
            parent_id = current.get("parent_branch_id")
            if parent_id:
                current = self.get_branch(parent_id)
            else:
                current = None

        lineage.reverse()  # Root first

        # Build cutoffs: each branch's cutoff is the NEXT branch's parent_event_id
        result = []
        for i, br in enumerate(lineage):
            if i < len(lineage) - 1:
                cutoff = lineage[i + 1].get("parent_event_id")
            else:
                cutoff = None  # Current branch has no cutoff
            result.append((br["branch_id"], cutoff))

        return result

    def get_lineage_events(
        self,
        workflow_run_id: str,
        branch_id: str = None,
        event_type: Union[DbEventType, List[DbEventType]] = None,
    ) -> List[Dict[str, Any]]:
        """
        Get all events in the branch lineage, respecting cutoffs.

        This is the primary method for reconstructing state - it returns events
        from the root branch through to the current branch, excluding events
        after cutoff points where branches fork.

        Uses a single $or query across all branches in lineage for efficiency.

        Args:
            workflow_run_id: Workflow ID
            branch_id: Branch to get lineage for (defaults to current branch)
            event_type: Optional filter - single DbEventType or list of DbEventTypes

        Returns:
            List of events in chronological order, respecting branch cutoffs
        """
        if branch_id is None:
            branch_id = self.get_current_branch_id(workflow_run_id)

        if branch_id is None:
            # Migrate legacy workflow to branch-based architecture
            branch_id = self.ensure_workflow_has_branch(workflow_run_id)

        lineage = self.get_branch_lineage(workflow_run_id, branch_id)

        if not lineage:
            return []

        # Build $or conditions for each branch with its cutoff
        or_conditions = []
        for br_id, cutoff_event_id in lineage:
            condition = {"branch_id": br_id}
            if cutoff_event_id:
                condition["event_id"] = {"$lte": cutoff_event_id}
            or_conditions.append(condition)

        # Single query with $or across all branches
        query = {"workflow_run_id": workflow_run_id, "$or": or_conditions}

        # Filter by event type(s)
        if event_type:
            if isinstance(event_type, list):
                # Multiple event types - use $in
                type_values = [
                    et.value if isinstance(et, DbEventType) else et
                    for et in event_type
                ]
                query["event_type"] = {"$in": type_values}
            else:
                # Single event type
                query["event_type"] = (
                    event_type.value if isinstance(event_type, DbEventType) else event_type
                )

        return list(self.events.find(query).sort("event_id", ASCENDING))

    def create_branch(
        self, workflow_run_id: str, parent_branch_id: str, parent_event_id: str
    ) -> str:
        """
        Create a new branch forking from a specific point.

        Args:
            workflow_run_id: Workflow ID
            parent_branch_id: Branch containing the parent event
            parent_event_id: Last event to include from parent (cutoff point)

        Returns:
            New branch ID
        """
        new_branch_id = f"br_{uuid7_str()}"

        # Get parent branch to copy its lineage
        parent_branch = self.get_branch(parent_branch_id)

        # Build new lineage from parent's lineage
        new_lineage = []
        if parent_branch and "lineage" in parent_branch:
            # Copy parent's lineage, updating the cutoff for the parent branch
            for entry in parent_branch["lineage"]:
                if entry["branch_id"] == parent_branch_id:
                    # This is the parent - set its cutoff to fork point
                    new_lineage.append(
                        {
                            "branch_id": entry["branch_id"],
                            "cutoff_event_id": parent_event_id,
                        }
                    )
                else:
                    # Ancestor - keep as-is
                    new_lineage.append(entry.copy())
        else:
            # Parent doesn't have lineage (old format) - create minimal lineage
            new_lineage.append(
                {"branch_id": parent_branch_id, "cutoff_event_id": parent_event_id}
            )

        # Add new branch (no cutoff - it's current)
        new_lineage.append({"branch_id": new_branch_id, "cutoff_event_id": None})

        self.branches.insert_one(
            {
                "branch_id": new_branch_id,
                "workflow_run_id": workflow_run_id,
                "lineage": new_lineage,
                "created_at": datetime.utcnow(),
            }
        )

        # Update workflow's current branch
        self.workflow_runs.update_one(
            {"workflow_run_id": workflow_run_id},
            {
                "$set": {
                    "current_branch_id": new_branch_id,
                    "updated_at": datetime.utcnow(),
                }
            },
        )

        return new_branch_id

    def jump_to_module(
        self, workflow_run_id: str, target_step: str, target_module: str
    ) -> str:
        """
        Jump back to a module by creating a new branch.

        "Jump to module_X" means:
        - Re-run module_X from its start
        - Keep all state up to (but not including) module_X's first event
        - Create new branch forking from that point

        Args:
            workflow_run_id: Workflow ID
            target_step: Step containing the target module
            target_module: Module to jump back to

        Returns:
            New branch ID

        Raises:
            ValueError: If target module not found in branch lineage
        """
        import logging

        logger = logging.getLogger(__name__)

        current_branch_id = self.get_current_branch_id(workflow_run_id)
        logger.info(
            f"[DB] jump_to_module: workflow={workflow_run_id}, target={target_step}/{target_module}, current_branch={current_branch_id}"
        )

        # Get all events in current lineage
        lineage_events = self.get_lineage_events(workflow_run_id, current_branch_id)

        # Find the first event of target module
        first_target_event = None
        for event in lineage_events:
            if (
                event.get("step_id") == target_step
                and event.get("module_name") == target_module
            ):
                first_target_event = event
                break

        if not first_target_event:
            raise ValueError(
                f"Module {target_step}/{target_module} not found in branch lineage"
            )

        logger.info(
            f"[DB] jump_to_module: first_target_event={first_target_event.get('event_id')}"
        )

        # Find the last event BEFORE the target module
        parent_event = None
        for event in lineage_events:
            if event["event_id"] >= first_target_event["event_id"]:
                break
            parent_event = event

        # Determine which branch the parent event belongs to
        if parent_event:
            parent_branch_id = parent_event["branch_id"]
            parent_event_id = parent_event["event_id"]
            logger.info(
                f"[DB] jump_to_module: parent_event={parent_event_id} on branch={parent_branch_id}"
            )
        else:
            # Jumping to very first module - fork from root with no events
            parent_branch_id = current_branch_id
            parent_event_id = None
            logger.info(f"[DB] jump_to_module: no parent event, forking from root")

        # Create new branch
        new_branch_id = self.create_branch(
            workflow_run_id=workflow_run_id,
            parent_branch_id=parent_branch_id,
            parent_event_id=parent_event_id,
        )

        logger.info(f"[DB] jump_to_module: created new branch={new_branch_id}")
        return new_branch_id

    # =========================================================================
    # State Reconstruction
    # =========================================================================

    def get_module_outputs(
        self, workflow_run_id: str, branch_id: str = None
    ) -> Dict[str, Any]:
        """
        Reconstruct all module outputs by replaying MODULE_COMPLETED events
        from the branch lineage.

        This respects branch cutoffs - when a branch forks, events after the
        fork point on the parent branch are excluded.

        Args:
            workflow_run_id: Workflow ID
            branch_id: Branch to reconstruct state for (defaults to current branch)

        Returns dict containing:
        - Raw module outputs keyed by module_name
        - State-mapped values keyed by their state keys (e.g., 'selected_image_groups')
        """
        events = self.get_lineage_events(
            workflow_run_id=workflow_run_id,
            branch_id=branch_id,
            event_type=DbEventType.MODULE_COMPLETED,
        )

        outputs = {}
        for event in events:
            module_name = event.get("module_name")
            data = event.get("data", {})

            if module_name:
                # Store raw outputs by module name
                outputs[module_name] = data

                # Also extract and store state-mapped values
                state_mapped = data.get("_state_mapped", {})
                for state_key, value in state_mapped.items():
                    outputs[state_key] = value

        return outputs

    def get_module_outputs_hierarchical(
        self, workflow_run_id: str, branch_id: str = None
    ) -> Dict[str, Any]:
        """
        Reconstruct module state in a hierarchical structure:
        step_id -> module_name -> {interaction_requested, interaction_response, module_completed}

        Each level includes _metadata.node_type for client-side node identification:
        - steps container: node_type = "steps_container"
        - step: node_type = "step"
        - module: node_type = "module"
        - event data: node_type = "event_data", event_type = "<event_type>"

        Also includes a flat 'state_mapped' section for quick access to
        state-mapped values.

        Args:
            workflow_run_id: Workflow ID
            branch_id: Branch to reconstruct state for (defaults to current branch)

        Returns:
            {
                "steps": {
                    "_metadata": { "node_type": "steps_container" },
                    "step_id": {
                        "_metadata": { "node_type": "step" },
                        "module_name": {
                            "_metadata": { "node_type": "module" },
                            "interaction_requested": {
                                "_metadata": { "node_type": "event_data", "event_type": "interaction_requested" },
                                ...data...
                            },
                            "interaction_response": { ... },
                            "module_completed": { ... }
                        }
                    }
                },
                "state_mapped": {
                    "key": value,  # Flat state-mapped values for quick access
                }
            }
        """
        # Get all relevant event types in a single query
        events = self.get_lineage_events(
            workflow_run_id=workflow_run_id,
            branch_id=branch_id,
            event_type=[
                DbEventType.INTERACTION_REQUESTED,
                DbEventType.INTERACTION_RESPONSE,
                DbEventType.MODULE_COMPLETED,
            ],
        )

        result = {
            "steps": {"_metadata": {"node_type": "steps_container"}},
            "state_mapped": {},
        }

        for event in events:
            event_type = event.get("event_type")
            step_id = event.get("step_id", "_unknown")
            module_name = event.get("module_name")
            data = event.get("data", {})

            # Only process events with a module_name
            if not module_name:
                continue

            # Initialize step if needed (with metadata)
            if step_id not in result["steps"]:
                result["steps"][step_id] = {"_metadata": {"node_type": "step"}}

            # Initialize module if needed (with metadata)
            if module_name not in result["steps"][step_id]:
                result["steps"][step_id][module_name] = {"_metadata": {"node_type": "module"}}

            # Add metadata to event data
            data_with_metadata = {
                "_metadata": {"node_type": "event_data", "event_type": event_type},
                **data,
            }

            # Store data under appropriate key based on event type
            if event_type == DbEventType.INTERACTION_REQUESTED.value:
                result["steps"][step_id][module_name]["interaction_requested"] = data_with_metadata
            elif event_type == DbEventType.INTERACTION_RESPONSE.value:
                result["steps"][step_id][module_name]["interaction_response"] = data_with_metadata
            elif event_type == DbEventType.MODULE_COMPLETED.value:
                result["steps"][step_id][module_name]["module_completed"] = data_with_metadata

                # Also extract state-mapped values to flat section
                state_mapped = data.get("_state_mapped", None)
                if state_mapped:
                    for state_key, value in state_mapped.items():
                        result["state_mapped"][state_key] = value

        return result

    def get_module_output(
        self, workflow_run_id: str, module_name: str
    ) -> Optional[Dict[str, Any]]:
        """Get the latest output from a specific module"""
        event = self.get_latest_event(
            workflow_run_id=workflow_run_id,
            event_type=DbEventType.MODULE_COMPLETED,
            module_name=module_name,
        )

        if event:
            return event.get("data")
        return None

    def get_step_outputs(self, workflow_run_id: str, step_id: str) -> Dict[str, Any]:
        """Get all module outputs for a specific step"""
        events = self.get_events(
            workflow_run_id=workflow_run_id,
            event_type=DbEventType.MODULE_COMPLETED,
            step_id=step_id,
        )

        outputs = {}
        for event in events:
            module_name = event.get("module_name")
            if module_name:
                outputs[module_name] = event.get("data", {})

        return outputs

    def get_workflow_position(
        self, workflow_run_id: str, branch_id: str = None
    ) -> Dict[str, Any]:
        """
        Get current workflow position (for resuming) using branch lineage.

        Args:
            workflow_run_id: Workflow ID
            branch_id: Branch to get position for (defaults to current branch)

        Returns:
            {
                "current_step": "step_id" or None,
                "current_module_index": int,
                "completed_steps": ["step1", "step2", ...],
                "pending_interaction": {...} or None
            }
        """
        # Get all events from branch lineage
        lineage_events = self.get_lineage_events(workflow_run_id, branch_id)

        # Extract step completed events from lineage
        completed_steps = []
        for event in lineage_events:
            if event.get("event_type") == DbEventType.STEP_COMPLETED.value:
                step_id = event.get("step_id")
                if step_id:
                    completed_steps.append(step_id)

        # Find the most recent STEP_STARTED event in lineage
        step_started = None
        for event in reversed(lineage_events):
            if event.get("event_type") == DbEventType.STEP_STARTED.value:
                step_started = event
                break

        current_step = None
        current_module_index = 0

        if step_started:
            step_id = step_started.get("step_id")
            if step_id not in completed_steps:
                current_step = step_id
                step_started_event_id = step_started.get("event_id")

                # Count completed modules in current step SINCE this step started
                # (events after step_started in the lineage)
                current_module_index = 0
                for event in lineage_events:
                    if event.get("event_id", "") > step_started_event_id:
                        if (
                            event.get("event_type")
                            == DbEventType.MODULE_COMPLETED.value
                            and event.get("step_id") == step_id
                        ):
                            current_module_index += 1

        # Check for pending interaction (find latest in lineage)
        pending_interaction = None
        interaction_requested = None
        interaction_response = None

        for event in reversed(lineage_events):
            if (
                event.get("event_type") == DbEventType.INTERACTION_REQUESTED.value
                and not interaction_requested
            ):
                interaction_requested = event
            if (
                event.get("event_type") == DbEventType.INTERACTION_RESPONSE.value
                and not interaction_response
            ):
                interaction_response = event
            if interaction_requested and interaction_response:
                break

        if interaction_requested:
            # Check if there's a response after this request
            req_id = interaction_requested.get("event_id", "")
            resp_id = (
                interaction_response.get("event_id", "") if interaction_response else ""
            )

            if not interaction_response or resp_id < req_id:
                pending_interaction = interaction_requested.get("data")

        return {
            "current_step": current_step,
            "current_module_index": current_module_index,
            "completed_steps": completed_steps,
            "pending_interaction": pending_interaction,
        }

    def get_retry_context(
        self, workflow_run_id: str, target_module: str
    ) -> Dict[str, Any]:
        """
        Get context for a retry operation.

        Builds a conversation history from all previous responses and retry feedback
        for this module. This allows multiple retries to accumulate context.

        Returns:
            {
                "conversation_history": [
                    {"role": "assistant", "content": "first response"},
                    {"role": "user", "content": "FEEDBACK: first feedback"},
                    {"role": "assistant", "content": "second response"},
                    {"role": "user", "content": "FEEDBACK: second feedback"},
                    ...
                ],
                "feedback": "latest feedback"  # For backwards compatibility
            }
        """
        import logging

        logger = logging.getLogger(__name__)

        conversation_history = []

        # Get all MODULE_COMPLETED events for target module (these are the AI responses)
        module_query = {
            "workflow_run_id": workflow_run_id,
            "event_type": DbEventType.MODULE_COMPLETED.value,  # Use .value for string comparison
            "module_name": target_module,
        }
        logger.info(f"[RETRY_CONTEXT] Querying MODULE_COMPLETED: {module_query}")
        module_completed_events = list(
            self.events.find(module_query).sort("timestamp", ASCENDING)
        )
        logger.info(
            f"[RETRY_CONTEXT] Found {len(module_completed_events)} MODULE_COMPLETED events for {target_module}"
        )

        # Get all RETRY_REQUESTED events for target module
        retry_query = {
            "workflow_run_id": workflow_run_id,
            "event_type": DbEventType.RETRY_REQUESTED.value,  # Use .value for string comparison
            "data.target_module": target_module,
        }
        logger.info(f"[RETRY_CONTEXT] Querying RETRY_REQUESTED: {retry_query}")
        retry_events = list(self.events.find(retry_query).sort("timestamp", ASCENDING))
        logger.info(
            f"[RETRY_CONTEXT] Found {len(retry_events)} RETRY_REQUESTED events for {target_module}"
        )

        # Build conversation history by interleaving responses and feedback chronologically
        # Each module completion is followed by a retry request (if any)
        for i, completed_event in enumerate(module_completed_events):
            # Add the AI response
            response_data = completed_event.get("data", {})
            logger.info(
                f"[RETRY_CONTEXT] Event {i} data keys: {list(response_data.keys())}"
            )
            # The response is typically in 'response' or 'response_text' field
            response_content = response_data.get("response") or response_data.get(
                "response_text"
            )
            logger.info(
                f"[RETRY_CONTEXT] Event {i} response_content type: {type(response_content).__name__}, has_value: {response_content is not None}"
            )
            if response_content:
                # Convert to string if it's a dict/list
                if isinstance(response_content, (dict, list)):
                    import json

                    response_content = json.dumps(response_content, indent=2)
                conversation_history.append(
                    {"role": "assistant", "content": str(response_content)}
                )

            # Find any retry feedback that came after this completion but before next completion
            completed_time = completed_event.get("timestamp")
            next_completed_time = (
                module_completed_events[i + 1].get("timestamp")
                if i + 1 < len(module_completed_events)
                else None
            )

            for retry_event in retry_events:
                retry_time = retry_event.get("timestamp")
                if retry_time and retry_time > completed_time:
                    if next_completed_time is None or retry_time < next_completed_time:
                        feedback = retry_event.get("data", {}).get("feedback")
                        if feedback:
                            conversation_history.append(
                                {
                                    "role": "user",
                                    "content": f"FEEDBACK FROM USER: {feedback}",
                                }
                            )

        # Get latest feedback for backwards compatibility
        latest_feedback = None
        if retry_events:
            latest_feedback = retry_events[-1].get("data", {}).get("feedback")

        logger.info(
            f"[RETRY_CONTEXT] Built conversation_history with {len(conversation_history)} messages"
        )
        return {
            "conversation_history": conversation_history,
            "feedback": latest_feedback,
        }

    # =========================================================================
    # Cleanup
    # =========================================================================

    def delete_workflow(self, workflow_run_id: str):
        """Delete a workflow and all its events"""
        self.workflow_runs.delete_one({"workflow_run_id": workflow_run_id})
        self.events.delete_many({"workflow_run_id": workflow_run_id})

    def reset_workflow(self, workflow_run_id: str):
        """Reset a workflow - delete all events but keep workflow record"""
        self.events.delete_many({"workflow_run_id": workflow_run_id})
        self.workflow_runs.update_one(
            {"workflow_run_id": workflow_run_id},
            {
                "$set": {
                    "status": "created",
                    "current_step": None,
                    "current_module": None,
                    "updated_at": datetime.utcnow(),
                }
            },
        )

        # Store reset event
        self.store_event(
            workflow_run_id=workflow_run_id,
            event_type=DbEventType.WORKFLOW_CREATED,
            data={"reset": True},
        )

    # =========================================================================
    # Token Usage Tracking
    # =========================================================================

    def store_token_usage(
        self,
        workflow_run_id: str,
        step_id: str,
        step_name: str,
        module_name: str,
        module_index: int,
        model: str,
        prompt_tokens: int,
        completion_tokens: int,
        cached_tokens: int,
        total_tokens: int,
    ):
        """
        Store token usage for a single API call.

        Args:
            workflow_run_id: Workflow ID
            step_id: Step identifier
            step_name: Human-readable step name
            module_name: Module name or "module_{index}" if unnamed
            module_index: Index of module in step
            model: Model name (e.g., "gpt-4o")
            prompt_tokens: Number of prompt tokens
            completion_tokens: Number of completion tokens
            cached_tokens: Number of cached tokens
            total_tokens: Total tokens used
        """
        self.tokens.insert_one(
            {
                "workflow_run_id": workflow_run_id,
                "timestamp": datetime.utcnow(),
                "step_id": step_id,
                "step_name": step_name,
                "module_name": module_name,
                "module_index": module_index,
                "model": model,
                "prompt_tokens": prompt_tokens,
                "completion_tokens": completion_tokens,
                "cached_tokens": cached_tokens,
                "total_tokens": total_tokens,
            }
        )

    def get_token_usage(self, workflow_run_id: str) -> List[Dict[str, Any]]:
        """
        Get all token usage records for a workflow.

        Returns list of token usage records with step/module context.
        """
        records = list(
            self.tokens.find(
                {"workflow_run_id": workflow_run_id},
                {"_id": 0},  # Exclude MongoDB _id field
            ).sort("timestamp", ASCENDING)
        )

        return records

    def get_workflow_status_display(self, workflow_run_id: str) -> Dict[str, Any]:
        """
        Get basic workflow data for status display.

        Returns:
        - Workflow metadata (id, project_name, status, timestamps)
        - Current position (step, completed steps)

        Note: Token usage is fetched separately via get_token_usage().
        Dynamic fields are resolved by the status-display endpoint using workflow config.
        """
        workflow = self.get_workflow(workflow_run_id)
        if not workflow:
            return None

        position = self.get_workflow_position(workflow_run_id)

        return {
            "workflow_run_id": workflow_run_id,
            "project_name": workflow.get("project_name", ""),
            "workflow_name": workflow.get("workflow_name", "default"),
            "status": workflow.get("status", "created"),
            "current_step": position.get("current_step"),
            "current_step_name": workflow.get("current_step_name"),
            "current_module": workflow.get("current_module"),
            "completed_steps": position.get("completed_steps", []),
            "created_at": workflow.get("created_at"),
            "updated_at": workflow.get("updated_at"),
            "completed_at": workflow.get("completed_at"),
            "current_workflow_version_id": workflow.get("current_workflow_version_id"),
        }

    def get_active_workflows(self, user_id: str = None) -> List[Dict[str, Any]]:
        """
        Get all active (non-completed, non-error) workflows with status data.

        Args:
            user_id: If provided, only return workflows for this user

        Returns list of workflow status objects for status display.
        """
        # Build query
        query = {"status": {"$nin": ["completed", "error"]}}
        if user_id:
            query["user_id"] = user_id

        # Find all active workflows
        active_workflows = list(self.workflow_runs.find(query))

        results = []
        for wf in active_workflows:
            workflow_run_id = wf.get("workflow_run_id")
            status_display = self.get_workflow_status_display(workflow_run_id)
            if status_display:
                results.append(status_display)

        return results

    def get_all_workflows(
        self, limit: int = 50, updated_since: datetime = None, user_id: str = None
    ) -> List[Dict[str, Any]]:
        """
        Get all workflows with status data (for status display).

        Args:
            limit: Maximum number of workflows to return
            updated_since: Only return workflows updated after this time
            user_id: If provided, only return workflows for this user

        Returns list ordered by updated_at descending.
        """
        query = {}
        if updated_since:
            query["updated_at"] = {"$gte": updated_since}
        if user_id:
            query["user_id"] = user_id

        workflows = list(
            self.workflow_runs.find(query).sort("updated_at", DESCENDING).limit(limit)
        )

        results = []
        for wf in workflows:
            workflow_run_id = wf.get("workflow_run_id")
            status_display = self.get_workflow_status_display(workflow_run_id)
            if status_display:
                results.append(status_display)

        return results

    # =========================================================================
    # Workflow Files (stores ws/ folder files in MongoDB)
    # =========================================================================

    def store_workflow_file(
        self,
        workflow_run_id: str,
        category: str,
        group_id: Optional[str],
        filename: str,
        content: Any,
        content_type: str = "text",
        metadata: Dict[str, Any] = None,
        branch_id: str = None,
    ) -> str:
        """
        Store a file in the workflow_files collection.

        Args:
            workflow_run_id: The workflow run this file belongs to
            category: File category ("api_calls", "outputs", "root")
            group_id: Group identifier (e.g., API call directory name)
            filename: Original filename
            content: File content (string for text, dict for json)
            content_type: "json" or "text"
            metadata: Additional metadata (step_id, provider, file_role, etc.)
            branch_id: Branch ID for file isolation (prevents overwrites on retry/jump)

        Returns:
            file_id of the stored file
        """
        file_id = f"wff_{uuid7_str()}"

        doc = {
            "file_id": file_id,
            "workflow_run_id": workflow_run_id,
            "branch_id": branch_id,  # For file isolation across branches
            "category": category,
            "group_id": group_id,
            "filename": filename,
            "content_type": content_type,
            "content": content,
            "metadata": metadata or {},
            "created_at": datetime.utcnow(),
        }

        self.workflow_files.insert_one(doc)
        return file_id

    def get_workflow_files(
        self,
        workflow_run_id: str,
        category: str = None,
        group_id: str = None,
        branch_id: str = None,
        since: str = None,
        step_id: str = None,
    ) -> List[Dict[str, Any]]:
        """
        Get files for a workflow run.

        Args:
            workflow_run_id: The workflow run ID
            category: Optional filter by category
            group_id: Optional filter by group (e.g., API call directory)
            branch_id: Optional filter by branch (for isolated file access)
            since: Optional ISO timestamp to filter files created after
            step_id: Optional filter by step_id in metadata

        Returns:
            List of file documents
        """
        query = {"workflow_run_id": workflow_run_id}
        if category:
            query["category"] = category
        if group_id:
            query["group_id"] = group_id
        if branch_id:
            query["branch_id"] = branch_id
        if since:
            # Parse ISO timestamp and filter by created_at
            try:
                since_dt = datetime.fromisoformat(since.replace("Z", "+00:00"))
                query["created_at"] = {"$gt": since_dt}
            except ValueError:
                pass  # Ignore invalid timestamp
        if step_id:
            query["metadata.step_id"] = step_id

        return list(self.workflow_files.find(query).sort("created_at", ASCENDING))

    def get_workflow_file(self, file_id: str) -> Optional[Dict[str, Any]]:
        """Get a single file by ID."""
        return self.workflow_files.find_one({"file_id": file_id})

    def get_workflow_file_by_name(
        self,
        workflow_run_id: str,
        filename: str,
        category: str = None,
        group_id: str = None,
        branch_id: str = None,
    ) -> Optional[Dict[str, Any]]:
        """
        Get a file by filename within a workflow run.

        Args:
            workflow_run_id: The workflow run ID
            filename: The filename to search for
            category: Optional filter by category
            group_id: Optional filter by group
            branch_id: Optional filter by branch (for isolated file access)

        Returns:
            File document or None if not found
        """
        query = {"workflow_run_id": workflow_run_id, "filename": filename}
        if category:
            query["category"] = category
        if group_id:
            query["group_id"] = group_id
        if branch_id:
            query["branch_id"] = branch_id

        # Return the most recent if multiple exist
        return self.workflow_files.find_one(query, sort=[("created_at", -1)])

    def get_api_call_files(self, workflow_run_id: str, group_id: str) -> Dict[str, Any]:
        """
        Get all files for a specific API call, organized by file role.

        Uses MongoDB $facet to categorize files by role in a single query.

        Args:
            workflow_run_id: The workflow run ID
            group_id: The API call group ID (directory name)

        Returns:
            Dict with files organized by role: {
                "request": {...},
                "response": {...},
                "schema": {...},
                "metadata": {...},
                "inputs": [...],
                "outputs": [...]
            }
        """
        pipeline = [
            {
                "$match": {
                    "workflow_run_id": workflow_run_id,
                    "category": "api_calls",
                    "group_id": group_id
                }
            },
            {
                "$facet": {
                    "request": [{"$match": {"metadata.file_role": "request"}}],
                    "response": [{"$match": {"metadata.file_role": "response"}}],
                    "schema": [{"$match": {"metadata.file_role": "schema"}}],
                    "metadata": [{"$match": {"metadata.file_role": "metadata"}}],
                    "inputs": [{"$match": {"metadata.file_role": "input"}}],
                    "outputs": [{"$match": {"metadata.file_role": "output"}}]
                }
            }
        ]

        results = list(self.workflow_files.aggregate(pipeline))
        if not results:
            return {
                "request": None,
                "response": None,
                "schema": None,
                "metadata": None,
                "inputs": [],
                "outputs": [],
            }

        facet_result = results[0]
        return {
            "request": facet_result["request"][0] if facet_result["request"] else None,
            "response": facet_result["response"][0] if facet_result["response"] else None,
            "schema": facet_result["schema"][0] if facet_result["schema"] else None,
            "metadata": facet_result["metadata"][0] if facet_result["metadata"] else None,
            "inputs": facet_result["inputs"],
            "outputs": facet_result["outputs"],
        }

    def list_api_calls(self, workflow_run_id: str) -> List[Dict[str, Any]]:
        """
        List all API calls for a workflow run.

        Returns list of unique group_ids with basic metadata.
        """
        # Get distinct group_ids for api_calls category
        pipeline = [
            {
                "$match": {
                    "workflow_run_id": workflow_run_id,
                    "category": "api_calls",
                    "metadata.file_role": "metadata",
                }
            },
            {"$project": {"group_id": 1, "metadata": 1, "created_at": 1}},
            {"$sort": {"created_at": ASCENDING}},
        ]

        return list(self.workflow_files.aggregate(pipeline))

    # ========== Workflow Recovery ==========

    def recover_workflow(self, workflow_run_id: str) -> Optional[Dict[str, Any]]:
        """
        Detect and recover from inconsistent workflow states.

        Uses event sourcing principle: the event log is source of truth.
        When status field doesn't match derived state from events, we:
        1. Find the last stable event
        2. Create a new branch with cutoff at that event
        3. Reset status to processing for re-execution

        Returns:
            None if workflow is consistent (no recovery needed)
            Dict with recovery info if recovery was applied:
            {
                "reason": "A1: Status awaiting_input but no pending interaction",
                "previous_branch_id": "br_xxx",
                "new_branch_id": "br_yyy",
                "cutoff_event_id": "evt_xxx"
            }
        """
        import logging

        logger = logging.getLogger(__name__)

        # 1. Get current state from workflow document (cached status)
        workflow = self.get_workflow(workflow_run_id)
        if not workflow:
            return None

        cached_status = workflow.get("status")

        # Skip if already in terminal state
        if cached_status in ["completed", "error"]:
            return None

        # 2. Derive true state from events
        position = self.get_workflow_position(workflow_run_id)
        pending_interaction = position.get("pending_interaction")
        completed_steps = position.get("completed_steps", [])

        # 3. Detect inconsistencies
        needs_recovery = False
        recovery_reason = None

        # A1: AWAITING_INPUT but no pending interaction
        if cached_status == "awaiting_input" and not pending_interaction:
            needs_recovery = True
            recovery_reason = "A1: Status awaiting_input but no pending interaction"

        # A2: PROCESSING but has pending interaction
        elif cached_status == "processing" and pending_interaction:
            needs_recovery = True
            recovery_reason = "A2: Status processing but has pending interaction"

        # A3: PROCESSING but all steps completed (check against workflow definition)
        elif cached_status == "processing":
            version_id = workflow.get("current_workflow_version_id") or workflow.get(
                "initial_workflow_version_id"
            )
            if version_id:
                resolved_workflow = self.get_resolved_workflow(version_id)
                if resolved_workflow:
                    all_step_ids = [
                        s.get("step_id") for s in resolved_workflow.get("steps", [])
                    ]
                    if all_step_ids and set(all_step_ids) <= set(completed_steps):
                        needs_recovery = True
                        recovery_reason = (
                            "A3: Status processing but all steps completed"
                        )

        if not needs_recovery:
            return None

        logger.info(
            f"[RECOVERY] Detected inconsistency for {workflow_run_id}: {recovery_reason}"
        )

        # 4. Find last stable event
        events = self.get_lineage_events(workflow_run_id)
        last_stable = self._find_last_stable_event(events)

        if not last_stable:
            logger.error(f"[RECOVERY] No stable event found for {workflow_run_id}")
            return None

        logger.info(
            f"[RECOVERY] Last stable event: {last_stable.get('event_type')} at {last_stable.get('event_id')}"
        )

        # 5. Create recovery branch
        # Use branch_id from last stable event, not current branch
        # This ensures correct lineage even if last stable event is from ancestor branch
        current_branch_id = workflow.get("current_branch_id")
        parent_branch_id = last_stable.get("branch_id")

        new_branch_id = self.create_branch(
            workflow_run_id=workflow_run_id,
            parent_branch_id=parent_branch_id,
            parent_event_id=last_stable.get("event_id"),
        )

        # 6. Update workflow status to processing (execution will set correct status)
        self.workflow_runs.update_one(
            {"workflow_run_id": workflow_run_id},
            {"$set": {"status": "processing", "updated_at": datetime.utcnow()}},
        )

        # 7. Store recovery event for audit
        self.store_event(
            workflow_run_id=workflow_run_id,
            event_type=DbEventType.WORKFLOW_RECOVERED,
            data={
                "reason": recovery_reason,
                "previous_branch_id": current_branch_id,
                "new_branch_id": new_branch_id,
                "cutoff_event_id": last_stable.get("event_id"),
            },
        )

        logger.info(
            f"[RECOVERY] Recovered {workflow_run_id}: {recovery_reason}. "
            f"Created branch {new_branch_id} from event {last_stable.get('event_id')}"
        )

        return {
            "reason": recovery_reason,
            "previous_branch_id": current_branch_id,
            "new_branch_id": new_branch_id,
            "cutoff_event_id": last_stable.get("event_id"),
        }

    # =========================================================================
    # Interaction History
    # =========================================================================

    def get_interaction_history(
        self, workflow_run_id: str, branch_id: str = None
    ) -> List[Dict[str, Any]]:
        """
        Get completed interaction history for a workflow.

        Queries INTERACTION_REQUESTED and INTERACTION_RESPONSE events from branch lineage,
        pairs them by interaction_id, and returns completed interactions.

        Args:
            workflow_run_id: Workflow ID
            branch_id: Branch to get history for (defaults to current branch)

        Returns:
            List of completed interactions, each containing:
            {
                "interaction_id": str,
                "request": {...},      # Full InteractionRequest data
                "response": {...},     # Full InteractionResponseData
                "timestamp": datetime, # When response was submitted
                "step_id": str,
                "module_name": str
            }
        """
        # Get all events from branch lineage
        lineage_events = self.get_lineage_events(workflow_run_id, branch_id)

        # Separate into requests and responses
        requests: Dict[str, Dict[str, Any]] = {}
        responses: Dict[str, Dict[str, Any]] = {}

        for event in lineage_events:
            event_type = event.get("event_type")
            data = event.get("data", {})
            interaction_id = data.get("interaction_id")

            if not interaction_id:
                continue

            if event_type == DbEventType.INTERACTION_REQUESTED.value:
                requests[interaction_id] = {
                    "event": event,
                    "data": data,
                }
            elif event_type == DbEventType.INTERACTION_RESPONSE.value:
                responses[interaction_id] = {
                    "event": event,
                    "data": data,
                }

        # Build completed interactions (those with both request and response)
        completed = []
        for interaction_id, req_info in requests.items():
            if interaction_id in responses:
                resp_info = responses[interaction_id]
                req_event = req_info["event"]
                resp_event = resp_info["event"]

                # Extract the inner response object (response data is {interaction_id, response: {...}})
                resp_data = resp_info["data"]
                inner_response = resp_data.get("response", resp_data)

                completed.append({
                    "interaction_id": interaction_id,
                    "request": req_info["data"],
                    "response": inner_response,
                    "timestamp": resp_event.get("timestamp"),
                    "step_id": req_event.get("step_id"),
                    "module_name": req_event.get("module_name"),
                })

        # Sort by timestamp (chronological order)
        completed.sort(key=lambda x: x.get("timestamp") or datetime.min)

        return completed

    def _find_last_stable_event(
        self, events: List[Dict[str, Any]]
    ) -> Optional[Dict[str, Any]]:
        """
        Find the last stable event in the event list for recovery branching.

        Stable events are points where the workflow was in a consistent state
        AND safe to use as a branch cutoff point:
        - STEP_COMPLETED: Step fully done
        - MODULE_COMPLETED: Module fully done

        NOT stable for recovery (would cause duplicates in history):
        - INTERACTION_RESPONSE: Using this as cutoff includes the interaction
          in old branch lineage, but recovery re-runs the module creating a
          duplicate. Cut at MODULE_COMPLETED before the interaction instead.

        Non-stable events (workflow may be mid-operation):
        - STEP_STARTED, MODULE_STARTED, INTERACTION_REQUESTED
        """
        stable_types = {
            DbEventType.STEP_COMPLETED.value,
            DbEventType.MODULE_COMPLETED.value,
        }

        for event in reversed(events):
            event_type = event.get("event_type")
            if event_type in stable_types:
                return event

        return None

    # =========================================================================
    # Workflow Resolutions (Execution Groups Feature)
    # =========================================================================

    def create_workflow_resolution(self, resolution: Dict[str, Any]) -> str:
        """
        Create a workflow resolution record.

        A resolution maps a source workflow version (with execution_groups) to a
        flattened workflow version for a specific set of capability requirements.

        Args:
            resolution: Resolution data containing:
                - workflow_template_id: Parent template ID
                - source_workflow_version_id: Raw workflow with execution_groups
                - resolved_workflow_version_id: Flattened workflow
                - requires: List of {capability, priority} dicts
                - selected_paths: Dict mapping group names to selected path names

        Returns:
            Generated workflow_resolution_id
        """
        resolution["workflow_resolution_id"] = f"res_{uuid7_str()}"
        resolution["created_at"] = datetime.utcnow()
        self.workflow_resolutions.insert_one(resolution)
        return resolution["workflow_resolution_id"]

    def get_workflow_resolution(self, workflow_resolution_id: str) -> Optional[Dict[str, Any]]:
        """Get a workflow resolution by ID."""
        return self.workflow_resolutions.find_one(
            {"workflow_resolution_id": workflow_resolution_id}
        )

    def get_workflow_resolutions_for_template(
        self,
        workflow_template_id: str,
        source_workflow_version_id: str = None
    ) -> List[Dict[str, Any]]:
        """
        Get all resolutions for a template, optionally filtered by source version.

        Args:
            workflow_template_id: Template to get resolutions for
            source_workflow_version_id: Optional filter by source version

        Returns:
            List of resolution documents
        """
        query = {"workflow_template_id": workflow_template_id}
        if source_workflow_version_id:
            query["source_workflow_version_id"] = source_workflow_version_id
        return list(self.workflow_resolutions.find(query).sort("created_at", -1))

    def get_resolutions_for_source_version(
        self,
        source_workflow_version_id: str
    ) -> List[Dict[str, Any]]:
        """Get all resolutions for a source workflow version."""
        return list(self.workflow_resolutions.find(
            {"source_workflow_version_id": source_workflow_version_id}
        ))

    def create_workflow_run_resolution(self, run_resolution: Dict[str, Any]) -> str:
        """
        Create a workflow run resolution record.

        Links a workflow run to a specific resolution, tracking which flattened
        workflow version the run is using.

        Args:
            run_resolution: Run resolution data containing:
                - workflow_run_id: The workflow run
                - workflow_resolution_id: The resolution being used
                - source_workflow_version_id: For version comparison on resume
                - client_capabilities: List of capabilities the client declared

        Returns:
            Generated workflow_run_resolution_id
        """
        run_resolution["workflow_run_resolution_id"] = f"runres_{uuid7_str()}"
        run_resolution["created_at"] = datetime.utcnow()
        run_resolution["is_active"] = True
        self.workflow_run_resolutions.insert_one(run_resolution)
        return run_resolution["workflow_run_resolution_id"]

    def get_active_run_resolution(self, workflow_run_id: str) -> Optional[Dict[str, Any]]:
        """
        Get the active resolution for a workflow run.

        Args:
            workflow_run_id: Workflow run to get resolution for

        Returns:
            Active run resolution document, or None if not found
        """
        return self.workflow_run_resolutions.find_one({
            "workflow_run_id": workflow_run_id,
            "is_active": True
        })

    def switch_run_resolution(
        self,
        workflow_run_id: str,
        new_resolution_id: str,
        client_capabilities: List[str],
        source_workflow_version_id: str
    ) -> str:
        """
        Switch the active resolution for a workflow run.

        Deactivates the current resolution and creates a new active one.
        Used when resuming a workflow after a new version is uploaded.

        Args:
            workflow_run_id: Workflow run to switch
            new_resolution_id: New resolution to activate
            client_capabilities: Client's current capabilities
            source_workflow_version_id: Source version of the new resolution

        Returns:
            New workflow_run_resolution_id
        """
        # Deactivate current active resolution(s)
        self.workflow_run_resolutions.update_many(
            {"workflow_run_id": workflow_run_id, "is_active": True},
            {"$set": {"is_active": False}}
        )

        # Create new active resolution
        return self.create_workflow_run_resolution({
            "workflow_run_id": workflow_run_id,
            "workflow_resolution_id": new_resolution_id,
            "source_workflow_version_id": source_workflow_version_id,
            "client_capabilities": client_capabilities
        })

    def get_run_resolution_history(self, workflow_run_id: str) -> List[Dict[str, Any]]:
        """
        Get the history of resolutions for a workflow run.

        Returns all resolutions (active and inactive) in chronological order.
        Useful for debugging and auditing version switches.

        Args:
            workflow_run_id: Workflow run to get history for

        Returns:
            List of run resolution documents sorted by created_at
        """
        return list(self.workflow_run_resolutions.find(
            {"workflow_run_id": workflow_run_id}
        ).sort("created_at", 1))

    def get_flattened_workflow_for_run(self, workflow_run_id: str) -> Optional[Dict[str, Any]]:
        """
        Get the flattened workflow for a workflow run using a single aggregation pipeline.

        Joins workflow_run_resolutions -> workflow_resolutions -> workflow_versions
        to retrieve the resolved_workflow in one database round trip.

        Args:
            workflow_run_id: Workflow run to get flattened workflow for

        Returns:
            Dict with 'resolved_workflow' and 'selected_paths', or None if not found
        """
        pipeline = [
            # Match active run resolution for this workflow run
            {"$match": {"workflow_run_id": workflow_run_id, "is_active": True}},
            # Join to workflow_resolutions to get resolved_workflow_version_id
            {"$lookup": {
                "from": "workflow_resolutions",
                "localField": "workflow_resolution_id",
                "foreignField": "workflow_resolution_id",
                "as": "resolution"
            }},
            {"$unwind": "$resolution"},
            # Join to workflow_versions to get the actual workflow
            {"$lookup": {
                "from": "workflow_versions",
                "localField": "resolution.resolved_workflow_version_id",
                "foreignField": "workflow_version_id",
                "as": "version"
            }},
            {"$unwind": "$version"},
            # Project only what we need
            {"$project": {
                "_id": 0,
                "resolved_workflow": "$version.resolved_workflow",
                "selected_paths": "$resolution.selected_paths"
            }},
            {"$limit": 1}
        ]

        results = list(self.workflow_run_resolutions.aggregate(pipeline))
        return results[0] if results else None

    def load_workflow_for_start(
        self,
        source_version_id: str,
        client_capabilities: List[str] = None
    ) -> Optional[Dict[str, Any]]:
        """
        Load workflow for starting, selecting flattened version if resolutions exist.

        Single pipeline that:
        1. Loads source version by ID
        2. Validates it's not flattened
        3. Gets template info
        4. Finds best matching resolution if capabilities provided
        5. Returns flattened workflow if resolution exists, otherwise source workflow

        Args:
            source_version_id: The source version to load
            client_capabilities: Client capabilities for resolution selection

        Returns:
            Dict with: workflow_template_name, workflow_template_id, resolved_workflow,
                      content_hash, source_version_id, selected_paths (if resolution used),
                      is_flattened (bool)
            Or None if version not found
        """
        if client_capabilities is None:
            client_capabilities = []

        pipeline = [
            # Start with the source version
            {"$match": {"workflow_version_id": source_version_id}},

            # Lookup the template
            {"$lookup": {
                "from": "workflow_templates",
                "localField": "workflow_template_id",
                "foreignField": "workflow_template_id",
                "as": "template"
            }},
            {"$unwind": {"path": "$template", "preserveNullAndEmptyArrays": True}},

            # Lookup matching resolutions for this source version
            {"$lookup": {
                "from": "workflow_resolutions",
                "let": {
                    "template_id": "$workflow_template_id",
                    "version_id": "$workflow_version_id"
                },
                "pipeline": [
                    {"$match": {
                        "$expr": {
                            "$and": [
                                {"$eq": ["$workflow_template_id", "$$template_id"]},
                                {"$eq": ["$source_workflow_version_id", "$$version_id"]},
                                # All required capabilities must be in client_capabilities
                                {"$setIsSubset": [
                                    {"$map": {
                                        "input": {"$ifNull": ["$requires", []]},
                                        "as": "req",
                                        "in": "$$req.capability"
                                    }},
                                    client_capabilities if client_capabilities else []
                                ]}
                            ]
                        }
                    }},
                    # Compute score
                    {"$addFields": {
                        "computed_score": {
                            "$sum": {
                                "$map": {
                                    "input": {"$ifNull": ["$requires", []]},
                                    "as": "req",
                                    "in": "$$req.priority"
                                }
                            }
                        }
                    }},
                    {"$sort": {"computed_score": -1}},
                    {"$limit": 1}
                ],
                "as": "resolutions"
            }},

            # Get first resolution if any
            {"$addFields": {
                "best_resolution": {"$arrayElemAt": ["$resolutions", 0]}
            }},

            # Lookup flattened version if resolution exists
            {"$lookup": {
                "from": "workflow_versions",
                "let": {"flattened_id": "$best_resolution.resolved_workflow_version_id"},
                "pipeline": [
                    {"$match": {
                        "$expr": {"$eq": ["$workflow_version_id", "$$flattened_id"]}
                    }}
                ],
                "as": "flattened_version"
            }},
            {"$addFields": {
                "flattened": {"$arrayElemAt": ["$flattened_version", 0]}
            }},

            # Project final result
            {"$project": {
                "_id": 0,
                "workflow_template_name": "$template.workflow_template_name",
                "workflow_template_id": "$workflow_template_id",
                "source_version_id": "$workflow_version_id",
                "content_hash": 1,
                "source_type": 1,
                # Use flattened workflow if available, otherwise source
                "resolved_workflow": {
                    "$ifNull": ["$flattened.resolved_workflow", "$resolved_workflow"]
                },
                "is_flattened": {
                    "$cond": {
                        "if": {"$ne": ["$flattened", None]},
                        "then": True,
                        "else": False
                    }
                },
                "selected_paths": "$best_resolution.selected_paths",
                "resolution_score": "$best_resolution.computed_score"
            }}
        ]

        results = list(self.workflow_versions.aggregate(pipeline))
        return results[0] if results else None

    def create_workflow_version_direct(
        self,
        template_id: str,
        resolved_workflow: Dict[str, Any],
        source_type: str = "flattened",
        content_hash: str = None
    ) -> str:
        """
        Get or create a flattened workflow version by content hash.

        Used for creating flattened workflow versions. When multiple source
        versions produce identical flattened content (e.g., only metadata like
        capability requirements changed), this returns the existing version
        rather than creating a duplicate.

        Args:
            template_id: Parent template ID
            resolved_workflow: The workflow JSON to store
            source_type: Source type (default "flattened")
            content_hash: Optional content hash (computed if not provided)

        Returns:
            workflow_version_id (existing or newly created)
        """
        import json
        import hashlib

        # Compute hash if not provided
        if not content_hash:
            json_str = json.dumps(resolved_workflow, sort_keys=True)
            content_hash = f"sha256:{hashlib.sha256(json_str.encode()).hexdigest()}"

        # Check if version with same hash already exists for this template
        existing = self.workflow_versions.find_one({
            "workflow_template_id": template_id,
            "content_hash": content_hash
        })
        if existing:
            return existing["workflow_version_id"]

        version_id = f"ver_{uuid7_str()}"
        self.workflow_versions.insert_one({
            "workflow_version_id": version_id,
            "workflow_template_id": template_id,
            "content_hash": content_hash,
            "source_type": source_type,
            "resolved_workflow": resolved_workflow,
            "created_at": datetime.utcnow()
        })
        return version_id

    def process_and_store_workflow_resolutions(
        self,
        resolved_workflow: Dict[str, Any],
        content_hash: str,
        source_type: str,
        workflow_template_name: str,
        user_id: str
    ) -> Tuple[str, str, bool]:
        """
        Process a resolved workflow and store all flattened resolutions.

        This is the main integration point for the execution_groups feature.
        It handles:
        1. Creating the source workflow version
        2. Scanning for pipeline.execution_groups
        3. Generating all path combinations
        4. Creating flattened workflow versions for each combination
        5. Creating workflow_resolution records linking source to flattened

        Args:
            resolved_workflow: Fully resolved workflow JSON (all $refs expanded)
            content_hash: SHA256 hash of submitted content
            source_type: "zip" or "json"
            workflow_template_name: The workflow_id from workflow JSON
            user_id: User ID (required)

        Returns:
            Tuple of (source_workflow_version_id, workflow_template_id, is_new)
        """
        import logging
        logger = logging.getLogger(__name__)

        # Import the processor
        from engine.execution_groups import ExecutionGroupsProcessor

        # Get or create the source workflow version
        source_version_id, template_id, is_new = self.get_or_create_workflow_version(
            content_hash=content_hash,
            source_type=source_type,
            resolved_workflow=resolved_workflow,
            workflow_template_name=workflow_template_name,
            user_id=user_id
        )

        # If not a new version, resolutions already exist
        if not is_new:
            logger.debug(f"[RESOLUTIONS] Source version {source_version_id} already exists, skipping flattening")
            return source_version_id, template_id, False

        # Process execution groups to generate all flattened variations
        processor = ExecutionGroupsProcessor()
        flattening_results = processor.process_workflow(resolved_workflow)

        logger.debug(f"[RESOLUTIONS] Generated {len(flattening_results)} flattened variations from source {source_version_id}")

        # Create resolutions for each flattened workflow
        for result in flattening_results:
            flattened_workflow = result["flattened_workflow"]
            requires = result["requires"]
            selected_paths = result["selected_paths"]

            # For no-execution-groups case, use source version directly
            if not selected_paths:
                # No execution groups - create single resolution pointing to source
                self.create_workflow_resolution({
                    "workflow_template_id": template_id,
                    "source_workflow_version_id": source_version_id,
                    "resolved_workflow_version_id": source_version_id,  # Same as source
                    "requires": requires,
                    "selected_paths": selected_paths
                })
                logger.debug(f"[RESOLUTIONS] Created passthrough resolution (no execution_groups)")
            else:
                # Create a new version for the flattened workflow
                flattened_version_id = self.create_workflow_version_direct(
                    template_id=template_id,
                    resolved_workflow=flattened_workflow,
                    source_type="flattened"
                )

                # Create resolution linking source to flattened
                self.create_workflow_resolution({
                    "workflow_template_id": template_id,
                    "source_workflow_version_id": source_version_id,
                    "resolved_workflow_version_id": flattened_version_id,
                    "requires": requires,
                    "selected_paths": selected_paths
                })

                paths_str = ", ".join(f"{k}={v}" for k, v in selected_paths.items())
                logger.debug(f"[RESOLUTIONS] Created resolution: {paths_str} -> {flattened_version_id}")

        return source_version_id, template_id, True

    def select_resolution_for_capabilities(
        self,
        workflow_template_id: str,
        source_workflow_version_id: str,
        client_capabilities: List[str]
    ) -> Optional[Dict[str, Any]]:
        """
        Select the best matching resolution for given client capabilities.

        Uses MongoDB aggregation for priority-based scoring:
        1. Filter resolutions where ALL required capabilities are present
        2. Compute score as sum of priority values
        3. Return resolution with highest score

        Args:
            workflow_template_id: Template to select resolution for
            source_workflow_version_id: Source version to filter by
            client_capabilities: List of capabilities the client supports

        Returns:
            Best matching resolution document with computed_score, or None
        """
        pipeline = [
            # Match by template and source version
            {
                "$match": {
                    "workflow_template_id": workflow_template_id,
                    "source_workflow_version_id": source_workflow_version_id
                }
            },
            # Filter where all required capabilities are in client_capabilities
            # Extract capability strings from requires array and check subset
            {
                "$match": {
                    "$expr": {
                        "$setIsSubset": [
                            {
                                "$map": {
                                    "input": {"$ifNull": ["$requires", []]},
                                    "as": "req",
                                    "in": "$$req.capability"
                                }
                            },
                            client_capabilities
                        ]
                    }
                }
            },
            # Compute score as sum of priorities
            {
                "$addFields": {
                    "computed_score": {
                        "$reduce": {
                            "input": {"$ifNull": ["$requires", []]},
                            "initialValue": 0,
                            "in": {
                                "$add": [
                                    "$$value",
                                    {"$ifNull": ["$$this.priority", 0]}
                                ]
                            }
                        }
                    }
                }
            },
            # Sort by score descending
            {"$sort": {"computed_score": -1}},
            # Return only the top result
            {"$limit": 1}
        ]

        results = list(self.workflow_resolutions.aggregate(pipeline))
        return results[0] if results else None

    def close(self):
        """Close database connection"""
        self.client.close()
