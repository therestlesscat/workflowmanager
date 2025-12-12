"""
Database Provider - MongoDB event store for workflow state.

Uses event sourcing pattern:
- All state changes are stored as immutable events
- Current state is derived by replaying events
- Full audit trail and ability to replay/debug
"""

from datetime import datetime
from typing import Dict, Any, List, Optional, Tuple
from enum import Enum
import uuid

from pymongo import MongoClient, ASCENDING, DESCENDING
from pymongo.database import Database
from pymongo.collection import Collection

# Import mixins for history, migrations, and config
from .database_history import DatabaseHistoryMixin
from .database_migrations import DatabaseMigrationsMixin
from .database_config import DatabaseConfigMixin


def uuid7_str() -> str:
    """
    Generate a UUID v7 string (time-sortable UUID).

    Uses Python's standard library uuid.uuid7() which handles
    sub-millisecond ordering correctly with a monotonic counter.

    Returns a 32-character hex string (no hyphens).
    """
    return uuid.uuid7().hex


class DbEventType(str, Enum):
    """Types of events stored in the database (for audit/replay purposes)"""
    # Workflow lifecycle
    WORKFLOW_CREATED = "workflow_created"
    WORKFLOW_RESUMED = "workflow_resumed"
    WORKFLOW_COMPLETED = "workflow_completed"
    WORKFLOW_ERROR = "workflow_error"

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


class DatabaseProvider(DatabaseHistoryMixin, DatabaseMigrationsMixin, DatabaseConfigMixin):
    """
    MongoDB-based event store for workflow state.

    Collections:
    - workflows: Workflow metadata (id, project_path, status, current_branch_id)
    - branches: Branch metadata (branch_id, parent_branch_id, parent_event_id)
    - events: Immutable event log with branch_id
    - tokens: Token usage per API call
    """

    def __init__(
        self,
        connection_string: str = "mongodb://localhost:27017",
        database_name: str = "workflow_db"
    ):
        self.client = MongoClient(connection_string)
        self.db: Database = self.client[database_name]
        self.workflows: Collection = self.db.workflows
        self.branches: Collection = self.db.branches
        self.events: Collection = self.db.events
        self.tokens: Collection = self.db.tokens
        self.workflow_templates: Collection = self.db.workflow_templates
        self.workflow_versions: Collection = self.db.workflow_versions
        self.option_usage: Collection = self.db.option_usage
        self.keyword_history: Collection = self.db.keyword_history
        self.config: Collection = self.db.config

        # Create indexes
        self._ensure_indexes()

    def _ensure_indexes(self):
        """Create necessary indexes for efficient queries"""
        # Workflows collection
        self.workflows.create_index("workflow_id", unique=True)
        self.workflows.create_index("project_path")

        # Branches collection
        self.branches.create_index("branch_id", unique=True)
        self.branches.create_index([
            ("workflow_id", ASCENDING),
            ("branch_id", ASCENDING)
        ])
        self.branches.create_index("parent_branch_id")

        # Events collection - primary query path for branch lineage
        self.events.create_index([
            ("workflow_id", ASCENDING),
            ("branch_id", ASCENDING),
            ("event_id", ASCENDING)
        ])
        self.events.create_index([
            ("workflow_id", ASCENDING),
            ("event_type", ASCENDING)
        ])
        self.events.create_index([
            ("workflow_id", ASCENDING),
            ("module_name", ASCENDING),
            ("event_id", DESCENDING)
        ])
        # Legacy index for timestamp-based queries (migration support)
        self.events.create_index([
            ("workflow_id", ASCENDING),
            ("timestamp", ASCENDING)
        ])

        # Tokens collection
        self.tokens.create_index([
            ("workflow_id", ASCENDING),
            ("timestamp", ASCENDING)
        ])

        # Workflow templates (stable identity by workflow_template_name)
        self.workflow_templates.create_index("workflow_template_id", unique=True)
        self.workflow_templates.create_index("workflow_template_name", unique=True)

        # Workflow versions (path-based, linked to templates)
        self.workflow_versions.create_index("workflow_version_id", unique=True)
        self.workflow_versions.create_index("workflow_path", unique=True)
        self.workflow_versions.create_index("workflow_template_id")

        # Option usage (normalized - one record per option per module)
        self.option_usage.create_index([
            ("workflow_template_id", ASCENDING),
            ("step_id", ASCENDING),
            ("module_name", ASCENDING),
            ("option", ASCENDING)
        ], unique=True)

        # Keyword history (normalized - one record per keyword per module)
        self.keyword_history.create_index([
            ("workflow_template_id", ASCENDING),
            ("step_id", ASCENDING),
            ("module_name", ASCENDING),
            ("keyword", ASCENDING)
        ], unique=True)
        self.keyword_history.create_index("expires")

        # Config collection (unique constraint on type + name)
        self.config.create_index([
            ("type", ASCENDING),
            ("name", ASCENDING)
        ], unique=True)

    # =========================================================================
    # Workflow Management
    # =========================================================================

    def get_or_create_workflow(
        self,
        project_path: str,
        workflow_name: str = "default",
        workflow_path: str = None,
        workflow_template_name: str = None
    ) -> tuple[str, bool, str]:
        """
        Get existing workflow for project or create new one.

        Args:
            project_path: Path to project folder
            workflow_name: Workflow identifier
            workflow_path: Path to workflow JSON file
            workflow_template_name: The workflow_id from workflow JSON (e.g., 'oms_video_generation')

        Returns:
            Tuple of (workflow_id, is_new, workflow_template_id)
        """
        # Try to find existing workflow for this project
        existing = self.workflows.find_one({
            "project_path": project_path,
            "workflow_name": workflow_name,
            "status": {"$nin": ["completed", "error"]}  # Only active workflows
        })

        import logging
        logger = logging.getLogger(__name__)

        template_id = None
        if existing:
            # Update workflow_path and version_id if provided (in case it changed)
            if workflow_path and workflow_template_name:
                version_id, template_id = self.get_or_create_workflow_version(workflow_path, workflow_template_name)
                self.workflows.update_one(
                    {"workflow_id": existing["workflow_id"]},
                    {"$set": {
                        "workflow_path": workflow_path,
                        "workflow_version_id": version_id
                    }}
                )
                logger.info(f"[DB] get_or_create_workflow: existing workflow={existing['workflow_id']}, version_id={version_id}")
            return existing["workflow_id"], False, template_id

        # Get or create workflow version (which also creates template if needed)
        version_id = None
        if workflow_path and workflow_template_name:
            version_id, template_id = self.get_or_create_workflow_version(workflow_path, workflow_template_name)

        # Create new workflow with root branch
        workflow_id = f"wf_{uuid.uuid4().hex[:12]}"
        branch_id = f"br_{uuid7_str()}"

        # Create root branch first with lineage containing just itself
        self.branches.insert_one({
            "branch_id": branch_id,
            "workflow_id": workflow_id,
            "lineage": [
                {"branch_id": branch_id, "cutoff_event_id": None}
            ],
            "created_at": datetime.utcnow()
        })

        # Create workflow with current_branch_id
        self.workflows.insert_one({
            "workflow_id": workflow_id,
            "project_path": project_path,
            "workflow_name": workflow_name,
            "workflow_path": workflow_path,
            "workflow_version_id": version_id,
            "current_branch_id": branch_id,
            "status": "created",
            "created_at": datetime.utcnow(),
            "updated_at": datetime.utcnow()
        })
        logger.info(f"[DB] get_or_create_workflow: new workflow={workflow_id}, branch={branch_id}, version_id={version_id}")

        # Store creation event
        self.store_event(
            workflow_id=workflow_id,
            event_type=DbEventType.WORKFLOW_CREATED,
            data={
                "project_path": project_path,
                "workflow_name": workflow_name,
                "workflow_path": workflow_path
            }
        )

        return workflow_id, True, template_id

    def get_workflow(self, workflow_id: str) -> Optional[Dict[str, Any]]:
        """Get workflow metadata by ID"""
        return self.workflows.find_one({"workflow_id": workflow_id})

    def get_workflow_by_project(self, project_path: str) -> Optional[Dict[str, Any]]:
        """Get active workflow for a project path"""
        return self.workflows.find_one({
            "project_path": project_path,
            "status": {"$nin": ["completed", "error"]}
        })

    def update_workflow_status(
        self,
        workflow_id: str,
        status: str,
        current_step: str = None,
        current_step_name: str = None,
        current_module: str = None
    ):
        """Update workflow status"""
        import logging
        logger = logging.getLogger(__name__)

        update = {
            "status": status,
            "updated_at": datetime.utcnow()
        }
        if current_step:
            update["current_step"] = current_step
        if current_step_name:
            update["current_step_name"] = current_step_name
        if current_module:
            update["current_module"] = current_module

        # Set completed_at timestamp only when workflow completes successfully
        if status == "completed":
            update["completed_at"] = datetime.utcnow()

        logger.info(f"[DB] update_workflow_status: workflow={workflow_id}, status={status}, update={update}")

        result = self.workflows.update_one(
            {"workflow_id": workflow_id},
            {"$set": update}
        )

        logger.info(f"[DB] update_workflow_status result: matched={result.matched_count}, modified={result.modified_count}")

    # =========================================================================
    # Event Storage
    # =========================================================================

    def store_event(
        self,
        workflow_id: str,
        event_type: DbEventType,
        data: Dict[str, Any] = None,
        step_id: str = None,
        module_name: str = None,
        branch_id: str = None
    ) -> str:
        """
        Store an immutable event.

        Args:
            workflow_id: Workflow ID
            event_type: Type of event
            data: Event data
            step_id: Step identifier
            module_name: Module name
            branch_id: Branch ID (if None, uses workflow's current_branch_id)

        Returns:
            Event ID (UUID v7 for time-sortability)
        """
        # Use UUID v7 for time-sortable event IDs
        event_id = f"evt_{uuid7_str()}"

        # Get branch_id from workflow if not provided
        if branch_id is None:
            workflow = self.get_workflow(workflow_id)
            branch_id = workflow.get("current_branch_id") if workflow else None

        event = {
            "event_id": event_id,
            "workflow_id": workflow_id,
            "branch_id": branch_id,
            "event_type": event_type.value if isinstance(event_type, DbEventType) else event_type,
            "timestamp": datetime.utcnow(),
            "data": data or {}
        }

        if step_id:
            event["step_id"] = step_id
        if module_name:
            event["module_name"] = module_name

        self.events.insert_one(event)
        return event_id

    def get_events(
        self,
        workflow_id: str,
        event_type: DbEventType = None,
        module_name: str = None,
        step_id: str = None,
        since: datetime = None,
        limit: int = None
    ) -> List[Dict[str, Any]]:
        """
        Query events with filters.
        """
        query = {"workflow_id": workflow_id}

        if event_type:
            query["event_type"] = event_type.value if isinstance(event_type, DbEventType) else event_type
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
        workflow_id: str,
        event_type: DbEventType = None,
        module_name: str = None
    ) -> Optional[Dict[str, Any]]:
        """Get the most recent event matching criteria"""
        query = {"workflow_id": workflow_id}

        if event_type:
            query["event_type"] = event_type.value if isinstance(event_type, DbEventType) else event_type
        if module_name:
            query["module_name"] = module_name

        return self.events.find_one(query, sort=[("timestamp", DESCENDING)])

    # =========================================================================
    # Branch Operations
    # =========================================================================

    def get_branch(self, branch_id: str) -> Optional[Dict[str, Any]]:
        """Get branch by ID."""
        return self.branches.find_one({"branch_id": branch_id})

    def get_current_branch_id(self, workflow_id: str) -> Optional[str]:
        """Get the current branch ID for a workflow."""
        workflow = self.get_workflow(workflow_id)
        return workflow.get("current_branch_id") if workflow else None

    def get_branch_lineage(self, workflow_id: str, branch_id: str) -> List[Tuple[str, Optional[str]]]:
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
        workflow_id: str,
        branch_id: str = None,
        event_type: DbEventType = None
    ) -> List[Dict[str, Any]]:
        """
        Get all events in the branch lineage, respecting cutoffs.

        This is the primary method for reconstructing state - it returns events
        from the root branch through to the current branch, excluding events
        after cutoff points where branches fork.

        Uses a single $or query across all branches in lineage for efficiency.

        Args:
            workflow_id: Workflow ID
            branch_id: Branch to get lineage for (defaults to current branch)
            event_type: Optional filter for event type

        Returns:
            List of events in chronological order, respecting branch cutoffs
        """
        if branch_id is None:
            branch_id = self.get_current_branch_id(workflow_id)

        if branch_id is None:
            # Migrate legacy workflow to branch-based architecture
            branch_id = self.ensure_workflow_has_branch(workflow_id)

        lineage = self.get_branch_lineage(workflow_id, branch_id)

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
        query = {
            "workflow_id": workflow_id,
            "$or": or_conditions
        }
        if event_type:
            query["event_type"] = event_type.value if isinstance(event_type, DbEventType) else event_type

        return list(self.events.find(query).sort("event_id", ASCENDING))

    def create_branch(
        self,
        workflow_id: str,
        parent_branch_id: str,
        parent_event_id: str
    ) -> str:
        """
        Create a new branch forking from a specific point.

        Args:
            workflow_id: Workflow ID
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
                    new_lineage.append({
                        "branch_id": entry["branch_id"],
                        "cutoff_event_id": parent_event_id
                    })
                else:
                    # Ancestor - keep as-is
                    new_lineage.append(entry.copy())
        else:
            # Parent doesn't have lineage (old format) - create minimal lineage
            new_lineage.append({
                "branch_id": parent_branch_id,
                "cutoff_event_id": parent_event_id
            })

        # Add new branch (no cutoff - it's current)
        new_lineage.append({
            "branch_id": new_branch_id,
            "cutoff_event_id": None
        })

        self.branches.insert_one({
            "branch_id": new_branch_id,
            "workflow_id": workflow_id,
            "lineage": new_lineage,
            "created_at": datetime.utcnow()
        })

        # Update workflow's current branch
        self.workflows.update_one(
            {"workflow_id": workflow_id},
            {"$set": {
                "current_branch_id": new_branch_id,
                "updated_at": datetime.utcnow()
            }}
        )

        return new_branch_id

    def jump_to_module(
        self,
        workflow_id: str,
        target_step: str,
        target_module: str
    ) -> str:
        """
        Jump back to a module by creating a new branch.

        "Jump to module_X" means:
        - Re-run module_X from its start
        - Keep all state up to (but not including) module_X's first event
        - Create new branch forking from that point

        Args:
            workflow_id: Workflow ID
            target_step: Step containing the target module
            target_module: Module to jump back to

        Returns:
            New branch ID

        Raises:
            ValueError: If target module not found in branch lineage
        """
        import logging
        logger = logging.getLogger(__name__)

        current_branch_id = self.get_current_branch_id(workflow_id)
        logger.info(f"[DB] jump_to_module: workflow={workflow_id}, target={target_step}/{target_module}, current_branch={current_branch_id}")

        # Get all events in current lineage
        lineage_events = self.get_lineage_events(workflow_id, current_branch_id)

        # Find the first event of target module
        first_target_event = None
        for event in lineage_events:
            if event.get("step_id") == target_step and event.get("module_name") == target_module:
                first_target_event = event
                break

        if not first_target_event:
            raise ValueError(f"Module {target_step}/{target_module} not found in branch lineage")

        logger.info(f"[DB] jump_to_module: first_target_event={first_target_event.get('event_id')}")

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
            logger.info(f"[DB] jump_to_module: parent_event={parent_event_id} on branch={parent_branch_id}")
        else:
            # Jumping to very first module - fork from root with no events
            parent_branch_id = current_branch_id
            parent_event_id = None
            logger.info(f"[DB] jump_to_module: no parent event, forking from root")

        # Create new branch
        new_branch_id = self.create_branch(
            workflow_id=workflow_id,
            parent_branch_id=parent_branch_id,
            parent_event_id=parent_event_id
        )

        logger.info(f"[DB] jump_to_module: created new branch={new_branch_id}")
        return new_branch_id

    # =========================================================================
    # State Reconstruction
    # =========================================================================

    def get_module_outputs(self, workflow_id: str, branch_id: str = None) -> Dict[str, Any]:
        """
        Reconstruct all module outputs by replaying MODULE_COMPLETED events
        from the branch lineage.

        This respects branch cutoffs - when a branch forks, events after the
        fork point on the parent branch are excluded.

        Args:
            workflow_id: Workflow ID
            branch_id: Branch to reconstruct state for (defaults to current branch)

        Returns dict containing:
        - Raw module outputs keyed by module_name
        - State-mapped values keyed by their state keys (e.g., 'selected_image_groups')
        """
        events = self.get_lineage_events(
            workflow_id=workflow_id,
            branch_id=branch_id,
            event_type=DbEventType.MODULE_COMPLETED
        )

        outputs = {}
        for event in events:
            module_name = event.get("module_name")
            data = event.get("data", {})

            if module_name:
                # Store raw outputs by module name
                outputs[module_name] = data

                # Also extract and store state-mapped values
                state_mapped = data.get('_state_mapped', {})
                for state_key, value in state_mapped.items():
                    outputs[state_key] = value

        return outputs

    def get_module_output(
        self,
        workflow_id: str,
        module_name: str
    ) -> Optional[Dict[str, Any]]:
        """Get the latest output from a specific module"""
        event = self.get_latest_event(
            workflow_id=workflow_id,
            event_type=DbEventType.MODULE_COMPLETED,
            module_name=module_name
        )

        if event:
            return event.get("data")
        return None

    def get_step_outputs(
        self,
        workflow_id: str,
        step_id: str
    ) -> Dict[str, Any]:
        """Get all module outputs for a specific step"""
        events = self.get_events(
            workflow_id=workflow_id,
            event_type=DbEventType.MODULE_COMPLETED,
            step_id=step_id
        )

        outputs = {}
        for event in events:
            module_name = event.get("module_name")
            if module_name:
                outputs[module_name] = event.get("data", {})

        return outputs

    def get_workflow_position(self, workflow_id: str, branch_id: str = None) -> Dict[str, Any]:
        """
        Get current workflow position (for resuming) using branch lineage.

        Args:
            workflow_id: Workflow ID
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
        lineage_events = self.get_lineage_events(workflow_id, branch_id)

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
                        if (event.get("event_type") == DbEventType.MODULE_COMPLETED.value and
                                event.get("step_id") == step_id):
                            current_module_index += 1

        # Check for pending interaction (find latest in lineage)
        pending_interaction = None
        interaction_requested = None
        interaction_response = None

        for event in reversed(lineage_events):
            if event.get("event_type") == DbEventType.INTERACTION_REQUESTED.value and not interaction_requested:
                interaction_requested = event
            if event.get("event_type") == DbEventType.INTERACTION_RESPONSE.value and not interaction_response:
                interaction_response = event
            if interaction_requested and interaction_response:
                break

        if interaction_requested:
            # Check if there's a response after this request
            req_id = interaction_requested.get("event_id", "")
            resp_id = interaction_response.get("event_id", "") if interaction_response else ""

            if not interaction_response or resp_id < req_id:
                pending_interaction = interaction_requested.get("data")

        return {
            "current_step": current_step,
            "current_module_index": current_module_index,
            "completed_steps": completed_steps,
            "pending_interaction": pending_interaction
        }

    def get_retry_context(
        self,
        workflow_id: str,
        target_module: str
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
            "workflow_id": workflow_id,
            "event_type": DbEventType.MODULE_COMPLETED.value,  # Use .value for string comparison
            "module_name": target_module
        }
        logger.info(f"[RETRY_CONTEXT] Querying MODULE_COMPLETED: {module_query}")
        module_completed_events = list(self.events.find(module_query).sort("timestamp", ASCENDING))
        logger.info(f"[RETRY_CONTEXT] Found {len(module_completed_events)} MODULE_COMPLETED events for {target_module}")

        # Get all RETRY_REQUESTED events for target module
        retry_query = {
            "workflow_id": workflow_id,
            "event_type": DbEventType.RETRY_REQUESTED.value,  # Use .value for string comparison
            "data.target_module": target_module
        }
        logger.info(f"[RETRY_CONTEXT] Querying RETRY_REQUESTED: {retry_query}")
        retry_events = list(self.events.find(retry_query).sort("timestamp", ASCENDING))
        logger.info(f"[RETRY_CONTEXT] Found {len(retry_events)} RETRY_REQUESTED events for {target_module}")

        # Build conversation history by interleaving responses and feedback chronologically
        # Each module completion is followed by a retry request (if any)
        for i, completed_event in enumerate(module_completed_events):
            # Add the AI response
            response_data = completed_event.get("data", {})
            logger.info(f"[RETRY_CONTEXT] Event {i} data keys: {list(response_data.keys())}")
            # The response is typically in 'response' or 'response_text' field
            response_content = response_data.get("response") or response_data.get("response_text")
            logger.info(f"[RETRY_CONTEXT] Event {i} response_content type: {type(response_content).__name__}, has_value: {response_content is not None}")
            if response_content:
                # Convert to string if it's a dict/list
                if isinstance(response_content, (dict, list)):
                    import json
                    response_content = json.dumps(response_content, indent=2)
                conversation_history.append({
                    "role": "assistant",
                    "content": str(response_content)
                })

            # Find any retry feedback that came after this completion but before next completion
            completed_time = completed_event.get("timestamp")
            next_completed_time = module_completed_events[i + 1].get("timestamp") if i + 1 < len(module_completed_events) else None

            for retry_event in retry_events:
                retry_time = retry_event.get("timestamp")
                if retry_time and retry_time > completed_time:
                    if next_completed_time is None or retry_time < next_completed_time:
                        feedback = retry_event.get("data", {}).get("feedback")
                        if feedback:
                            conversation_history.append({
                                "role": "user",
                                "content": f"FEEDBACK FROM USER: {feedback}"
                            })

        # Get latest feedback for backwards compatibility
        latest_feedback = None
        if retry_events:
            latest_feedback = retry_events[-1].get("data", {}).get("feedback")

        logger.info(f"[RETRY_CONTEXT] Built conversation_history with {len(conversation_history)} messages")
        return {
            "conversation_history": conversation_history,
            "feedback": latest_feedback
        }

    # =========================================================================
    # Cleanup
    # =========================================================================

    def delete_workflow(self, workflow_id: str):
        """Delete a workflow and all its events"""
        self.workflows.delete_one({"workflow_id": workflow_id})
        self.events.delete_many({"workflow_id": workflow_id})

    def reset_workflow(self, workflow_id: str):
        """Reset a workflow - delete all events but keep workflow record"""
        self.events.delete_many({"workflow_id": workflow_id})
        self.workflows.update_one(
            {"workflow_id": workflow_id},
            {"$set": {
                "status": "created",
                "current_step": None,
                "current_module": None,
                "updated_at": datetime.utcnow()
            }}
        )

        # Store reset event
        self.store_event(
            workflow_id=workflow_id,
            event_type=DbEventType.WORKFLOW_CREATED,
            data={"reset": True}
        )

    # =========================================================================
    # Token Usage Tracking
    # =========================================================================

    def store_token_usage(
        self,
        workflow_id: str,
        step_id: str,
        step_name: str,
        module_name: str,
        module_index: int,
        model: str,
        prompt_tokens: int,
        completion_tokens: int,
        cached_tokens: int,
        total_tokens: int
    ):
        """
        Store token usage for a single API call.

        Args:
            workflow_id: Workflow ID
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
        self.tokens.insert_one({
            "workflow_id": workflow_id,
            "timestamp": datetime.utcnow(),
            "step_id": step_id,
            "step_name": step_name,
            "module_name": module_name,
            "module_index": module_index,
            "model": model,
            "prompt_tokens": prompt_tokens,
            "completion_tokens": completion_tokens,
            "cached_tokens": cached_tokens,
            "total_tokens": total_tokens
        })

    def get_token_usage(self, workflow_id: str) -> List[Dict[str, Any]]:
        """
        Get all token usage records for a workflow.

        Returns list of token usage records with step/module context.
        """
        records = list(self.tokens.find(
            {"workflow_id": workflow_id},
            {"_id": 0}  # Exclude MongoDB _id field
        ).sort("timestamp", ASCENDING))

        return records

    def get_workflow_status_display(self, workflow_id: str) -> Dict[str, Any]:
        """
        Get basic workflow data for status display.

        Returns:
        - Workflow metadata (id, project_path, status, timestamps)
        - Current position (step, completed steps)

        Note: Token usage is fetched separately via get_token_usage().
        Dynamic fields are resolved by the status-display endpoint using workflow config.
        """
        workflow = self.get_workflow(workflow_id)
        if not workflow:
            return None

        position = self.get_workflow_position(workflow_id)

        return {
            "workflow_id": workflow_id,
            "project_path": workflow.get("project_path", ""),
            "workflow_name": workflow.get("workflow_name", "default"),
            "status": workflow.get("status", "created"),
            "current_step": position.get("current_step"),
            "current_step_name": workflow.get("current_step_name"),
            "current_module": workflow.get("current_module"),
            "completed_steps": position.get("completed_steps", []),
            "created_at": workflow.get("created_at"),
            "updated_at": workflow.get("updated_at"),
            "completed_at": workflow.get("completed_at")
        }

    def get_active_workflows(self) -> List[Dict[str, Any]]:
        """
        Get all active (non-completed, non-error) workflows with status data.

        Returns list of workflow status objects for status display.
        """
        # Find all active workflows
        active_workflows = list(self.workflows.find({
            "status": {"$nin": ["completed", "error"]}
        }))

        results = []
        for wf in active_workflows:
            workflow_id = wf.get("workflow_id")
            status_display = self.get_workflow_status_display(workflow_id)
            if status_display:
                results.append(status_display)

        return results

    def get_all_workflows(self, limit: int = 50, updated_since: datetime = None) -> List[Dict[str, Any]]:
        """
        Get all workflows with status data (for status display).

        Args:
            limit: Maximum number of workflows to return
            updated_since: Only return workflows updated after this time

        Returns list ordered by updated_at descending.
        """
        query = {}
        if updated_since:
            query["updated_at"] = {"$gte": updated_since}

        workflows = list(self.workflows.find(query).sort("updated_at", DESCENDING).limit(limit))

        results = []
        for wf in workflows:
            workflow_id = wf.get("workflow_id")
            status_display = self.get_workflow_status_display(workflow_id)
            if status_display:
                # Include workflow_path for display field resolution
                status_display["workflow_path"] = wf.get("workflow_path")
                results.append(status_display)

        return results

    def close(self):
        """Close database connection"""
        self.client.close()
