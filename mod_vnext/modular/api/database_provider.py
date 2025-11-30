"""
Database Provider - MongoDB event store for workflow state.

Uses event sourcing pattern:
- All state changes are stored as immutable events
- Current state is derived by replaying events
- Full audit trail and ability to replay/debug
"""

from datetime import datetime
from typing import Dict, Any, List, Optional
from enum import Enum
import uuid

from pymongo import MongoClient, ASCENDING, DESCENDING
from pymongo.database import Database
from pymongo.collection import Collection


class EventType(str, Enum):
    """Types of events stored in the database"""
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

    # Retry
    RETRY_REQUESTED = "retry_requested"

    # Data events
    OUTPUT_STORED = "output_stored"

    # Status updates (for status display)
    STATUS_UPDATE = "status_update"
    TOKEN_UPDATE = "token_update"


class DatabaseProvider:
    """
    MongoDB-based event store for workflow state.

    Collections:
    - workflows: Workflow metadata (id, project_path, status, created_at)
    - events: Immutable event log
    """

    def __init__(
        self,
        connection_string: str = "mongodb://localhost:27017",
        database_name: str = "workflow_db"
    ):
        self.client = MongoClient(connection_string)
        self.db: Database = self.client[database_name]
        self.workflows: Collection = self.db.workflows
        self.events: Collection = self.db.events

        # Create indexes
        self._ensure_indexes()

    def _ensure_indexes(self):
        """Create necessary indexes for efficient queries"""
        # Workflows collection
        self.workflows.create_index("workflow_id", unique=True)
        self.workflows.create_index("project_path")

        # Events collection
        self.events.create_index([
            ("workflow_id", ASCENDING),
            ("timestamp", ASCENDING)
        ])
        self.events.create_index([
            ("workflow_id", ASCENDING),
            ("event_type", ASCENDING)
        ])
        self.events.create_index([
            ("workflow_id", ASCENDING),
            ("module_name", ASCENDING),
            ("timestamp", DESCENDING)
        ])

    # =========================================================================
    # Workflow Management
    # =========================================================================

    def get_or_create_workflow(
        self,
        project_path: str,
        workflow_name: str = "default",
        workflow_path: str = None
    ) -> tuple[str, bool]:
        """
        Get existing workflow for project or create new one.

        Args:
            project_path: Path to project folder
            workflow_name: Workflow identifier
            workflow_path: Path to workflow JSON file

        Returns:
            Tuple of (workflow_id, is_new)
        """
        # Try to find existing workflow for this project
        existing = self.workflows.find_one({
            "project_path": project_path,
            "workflow_name": workflow_name,
            "status": {"$nin": ["completed", "error"]}  # Only active workflows
        })

        if existing:
            # Update workflow_path if provided (in case it changed)
            if workflow_path:
                self.workflows.update_one(
                    {"workflow_id": existing["workflow_id"]},
                    {"$set": {"workflow_path": workflow_path}}
                )
            return existing["workflow_id"], False

        # Create new workflow
        workflow_id = f"wf_{uuid.uuid4().hex[:12]}"
        self.workflows.insert_one({
            "workflow_id": workflow_id,
            "project_path": project_path,
            "workflow_name": workflow_name,
            "workflow_path": workflow_path,
            "status": "created",
            "created_at": datetime.utcnow(),
            "updated_at": datetime.utcnow()
        })

        # Store creation event
        self.store_event(
            workflow_id=workflow_id,
            event_type=EventType.WORKFLOW_CREATED,
            data={
                "project_path": project_path,
                "workflow_name": workflow_name,
                "workflow_path": workflow_path
            }
        )

        return workflow_id, True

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
        current_module: str = None
    ):
        """Update workflow status"""
        update = {
            "status": status,
            "updated_at": datetime.utcnow()
        }
        if current_step:
            update["current_step"] = current_step
        if current_module:
            update["current_module"] = current_module

        self.workflows.update_one(
            {"workflow_id": workflow_id},
            {"$set": update}
        )

    # =========================================================================
    # Event Storage
    # =========================================================================

    def store_event(
        self,
        workflow_id: str,
        event_type: EventType,
        data: Dict[str, Any] = None,
        step_id: str = None,
        module_name: str = None
    ) -> str:
        """
        Store an immutable event.

        Returns:
            Event ID
        """
        event_id = f"evt_{uuid.uuid4().hex[:12]}"

        event = {
            "event_id": event_id,
            "workflow_id": workflow_id,
            "event_type": event_type.value if isinstance(event_type, EventType) else event_type,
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
        event_type: EventType = None,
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
            query["event_type"] = event_type.value if isinstance(event_type, EventType) else event_type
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
        event_type: EventType = None,
        module_name: str = None
    ) -> Optional[Dict[str, Any]]:
        """Get the most recent event matching criteria"""
        query = {"workflow_id": workflow_id}

        if event_type:
            query["event_type"] = event_type.value if isinstance(event_type, EventType) else event_type
        if module_name:
            query["module_name"] = module_name

        return self.events.find_one(query, sort=[("timestamp", DESCENDING)])

    # =========================================================================
    # State Reconstruction
    # =========================================================================

    def get_module_outputs(self, workflow_id: str) -> Dict[str, Any]:
        """
        Reconstruct all module outputs by replaying MODULE_COMPLETED events.

        Returns dict containing:
        - Raw module outputs keyed by module_name
        - State-mapped values keyed by their state keys (e.g., 'selected_image_groups')
        """
        events = self.get_events(
            workflow_id=workflow_id,
            event_type=EventType.MODULE_COMPLETED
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
            event_type=EventType.MODULE_COMPLETED,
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
            event_type=EventType.MODULE_COMPLETED,
            step_id=step_id
        )

        outputs = {}
        for event in events:
            module_name = event.get("module_name")
            if module_name:
                outputs[module_name] = event.get("data", {})

        return outputs

    def get_workflow_position(self, workflow_id: str) -> Dict[str, Any]:
        """
        Get current workflow position (for resuming).

        Returns:
            {
                "current_step": "step_id" or None,
                "current_module_index": int,
                "completed_steps": ["step1", "step2", ...],
                "pending_interaction": {...} or None
            }
        """
        # Get completed steps
        step_completed_events = self.get_events(
            workflow_id=workflow_id,
            event_type=EventType.STEP_COMPLETED
        )
        completed_steps = [e.get("step_id") for e in step_completed_events if e.get("step_id")]

        # Get current step (most recent STEP_STARTED without matching STEP_COMPLETED)
        step_started = self.get_latest_event(
            workflow_id=workflow_id,
            event_type=EventType.STEP_STARTED
        )

        current_step = None
        current_module_index = 0

        if step_started:
            step_id = step_started.get("step_id")
            if step_id not in completed_steps:
                current_step = step_id

                # Count completed modules in current step
                module_events = self.get_events(
                    workflow_id=workflow_id,
                    event_type=EventType.MODULE_COMPLETED,
                    step_id=step_id
                )
                current_module_index = len(module_events)

        # Check for pending interaction
        pending_interaction = None
        interaction_requested = self.get_latest_event(
            workflow_id=workflow_id,
            event_type=EventType.INTERACTION_REQUESTED
        )

        if interaction_requested:
            # Check if there's a response after this request
            response = self.get_latest_event(
                workflow_id=workflow_id,
                event_type=EventType.INTERACTION_RESPONSE
            )

            if not response or response["timestamp"] < interaction_requested["timestamp"]:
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
            "event_type": EventType.MODULE_COMPLETED.value,  # Use .value for string comparison
            "module_name": target_module
        }
        logger.info(f"[RETRY_CONTEXT] Querying MODULE_COMPLETED: {module_query}")
        module_completed_events = list(self.events.find(module_query).sort("timestamp", ASCENDING))
        logger.info(f"[RETRY_CONTEXT] Found {len(module_completed_events)} MODULE_COMPLETED events for {target_module}")

        # Get all RETRY_REQUESTED events for target module
        retry_query = {
            "workflow_id": workflow_id,
            "event_type": EventType.RETRY_REQUESTED.value,  # Use .value for string comparison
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
            event_type=EventType.WORKFLOW_CREATED,
            data={"reset": True}
        )

    # =========================================================================
    # Status Updates
    # =========================================================================

    def update_status(
        self,
        workflow_id: str,
        updates: Dict[str, Any]
    ):
        """
        Store a status update event and update workflow document.

        Args:
            workflow_id: Workflow ID
            updates: Status fields to update (duration, tones, theme, etc.)
        """
        # Store as event
        self.store_event(
            workflow_id=workflow_id,
            event_type=EventType.STATUS_UPDATE,
            data=updates
        )

        # Also update workflow document for quick access
        self.workflows.update_one(
            {"workflow_id": workflow_id},
            {
                "$set": {
                    "status_data": updates,
                    "updated_at": datetime.utcnow()
                }
            }
        )

    def update_tokens(
        self,
        workflow_id: str,
        last_call_tokens: Dict[str, Any],
        session_tokens: Dict[str, Any],
        total_tokens: Dict[str, Any]
    ):
        """
        Store token usage update.

        Args:
            workflow_id: Workflow ID
            last_call_tokens: Token usage for last API call
            session_tokens: Cumulative session tokens
            total_tokens: All-time total tokens
        """
        token_data = {
            "last_call_tokens": last_call_tokens,
            "session_tokens": session_tokens,
            "total_tokens": total_tokens
        }

        # Store as event
        self.store_event(
            workflow_id=workflow_id,
            event_type=EventType.TOKEN_UPDATE,
            data=token_data
        )

        # Update workflow document
        self.workflows.update_one(
            {"workflow_id": workflow_id},
            {
                "$set": {
                    "token_data": token_data,
                    "updated_at": datetime.utcnow()
                }
            }
        )

    def get_workflow_status_display(self, workflow_id: str) -> Dict[str, Any]:
        """
        Get full status display data for a workflow.

        Returns all relevant data for status display including:
        - Workflow metadata
        - Current step/module
        - Status updates (duration, theme, aesthetic, etc.)
        - Token usage
        """
        workflow = self.get_workflow(workflow_id)
        if not workflow:
            return None

        position = self.get_workflow_position(workflow_id)

        # Get latest status update
        status_event = self.get_latest_event(
            workflow_id=workflow_id,
            event_type=EventType.STATUS_UPDATE
        )

        # Get latest token update
        token_event = self.get_latest_event(
            workflow_id=workflow_id,
            event_type=EventType.TOKEN_UPDATE
        )

        return {
            "workflow_id": workflow_id,
            "project_path": workflow.get("project_path", ""),
            "workflow_name": workflow.get("workflow_name", "default"),
            "status": workflow.get("status", "created"),
            "current_step": position.get("current_step"),
            "current_module": workflow.get("current_module"),
            "completed_steps": position.get("completed_steps", []),
            "created_at": workflow.get("created_at"),
            "updated_at": workflow.get("updated_at"),
            "status_data": status_event.get("data", {}) if status_event else {},
            "token_data": token_event.get("data", {}) if token_event else {}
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

    def get_all_workflows(self, limit: int = 50) -> List[Dict[str, Any]]:
        """
        Get all workflows with status data (for status display).

        Returns list ordered by updated_at descending.
        """
        workflows = list(self.workflows.find().sort("updated_at", DESCENDING).limit(limit))

        results = []
        for wf in workflows:
            workflow_id = wf.get("workflow_id")
            status_display = self.get_workflow_status_display(workflow_id)
            if status_display:
                results.append(status_display)

        return results

    # =========================================================================
    # Option Usage History (per workflow path)
    # =========================================================================

    def get_option_usage(self, workflow_path: str, step_id: str, module_name: str) -> Dict[str, str]:
        """
        Get option usage history for a specific step/module.

        Args:
            workflow_path: Path to workflow JSON (used as key)
            step_id: Step identifier
            module_name: Module name

        Returns:
            Dict mapping option_key -> last_used timestamp (ISO format)
        """
        # Use a separate collection for usage history
        collection = self.db["option_usage"]

        doc = collection.find_one({
            "workflow_path": workflow_path,
            "step_id": step_id,
            "module_name": module_name
        })

        if doc:
            return doc.get("usage", {})
        return {}

    def update_option_usage(
        self,
        workflow_path: str,
        step_id: str,
        module_name: str,
        option_key: str,
        timestamp: str
    ):
        """
        Update usage timestamp for an option.

        Args:
            workflow_path: Path to workflow JSON
            step_id: Step identifier
            module_name: Module name
            option_key: Option key (from history_key_format)
            timestamp: ISO format timestamp
        """
        collection = self.db["option_usage"]

        collection.update_one(
            {
                "workflow_path": workflow_path,
                "step_id": step_id,
                "module_name": module_name
            },
            {
                "$set": {
                    f"usage.{option_key}": timestamp,
                    "updated_at": datetime.utcnow()
                }
            },
            upsert=True
        )

    def get_all_option_usage(self, workflow_path: str) -> Dict[str, Dict[str, Dict[str, str]]]:
        """
        Get all option usage history for a workflow.

        Returns:
            Nested dict: {step_id: {module_name: {option_key: timestamp}}}
        """
        collection = self.db["option_usage"]

        result = {}
        for doc in collection.find({"workflow_path": workflow_path}):
            step_id = doc.get("step_id", "")
            module_name = doc.get("module_name", "")
            usage = doc.get("usage", {})

            if step_id not in result:
                result[step_id] = {}
            result[step_id][module_name] = usage

        return result

    # =========================================================================
    # Keyword History (per workflow path)
    # =========================================================================

    def get_keyword_history(self, workflow_path: str) -> Dict[str, Any]:
        """
        Get keyword usage history for a workflow.

        Args:
            workflow_path: Path to workflow JSON (used as key)

        Returns:
            Dict with 'keyword_usage' containing keyword -> {total_weight, last_used, expires, source, category}
        """
        collection = self.db["keyword_history"]

        doc = collection.find_one({"workflow_path": workflow_path})
        if doc:
            return {"keyword_usage": doc.get("keyword_usage", {})}
        return {"keyword_usage": {}}

    def update_keyword(
        self,
        workflow_path: str,
        keyword: str,
        weight: int,
        source: str,
        last_used: str,
        expires: str,
        category: Optional[str] = None
    ):
        """
        Update or insert a keyword in history.

        Args:
            workflow_path: Path to workflow JSON
            keyword: The keyword (lowercase)
            weight: Weight to add to total
            source: 'generated' or 'selected'
            last_used: ISO timestamp
            expires: ISO timestamp for expiry
            category: Optional category (e.g., 'setting', 'object')
        """
        collection = self.db["keyword_history"]

        # Use dot notation to update nested field
        update_ops = {
            "$inc": {f"keyword_usage.{keyword}.total_weight": weight},
            "$set": {
                f"keyword_usage.{keyword}.last_used": last_used,
                f"keyword_usage.{keyword}.expires": expires,
                "updated_at": datetime.utcnow()
            }
        }

        # Only set source if not already 'selected' (don't downgrade)
        # We'll handle this in a separate operation if needed
        if source:
            update_ops["$set"][f"keyword_usage.{keyword}.source"] = source

        if category:
            update_ops["$set"][f"keyword_usage.{keyword}.category"] = category

        collection.update_one(
            {"workflow_path": workflow_path},
            update_ops,
            upsert=True
        )

    def update_keyword_to_selected(
        self,
        workflow_path: str,
        keyword: str,
        last_used: str,
        expires: str,
        category: Optional[str] = None
    ):
        """
        Update a keyword to 'selected' status with new expiry.

        Args:
            workflow_path: Path to workflow JSON
            keyword: The keyword (lowercase)
            last_used: ISO timestamp
            expires: ISO timestamp for expiry
            category: Optional category
        """
        collection = self.db["keyword_history"]

        update_ops = {
            "$set": {
                f"keyword_usage.{keyword}.source": "selected",
                f"keyword_usage.{keyword}.last_used": last_used,
                f"keyword_usage.{keyword}.expires": expires,
                "updated_at": datetime.utcnow()
            }
        }

        if category:
            update_ops["$set"][f"keyword_usage.{keyword}.category"] = category

        # If keyword doesn't exist, create it with default weight
        collection.update_one(
            {"workflow_path": workflow_path},
            update_ops,
            upsert=True
        )

        # Ensure total_weight exists
        collection.update_one(
            {
                "workflow_path": workflow_path,
                f"keyword_usage.{keyword}.total_weight": {"$exists": False}
            },
            {"$set": {f"keyword_usage.{keyword}.total_weight": 50}}
        )

    def save_keyword_history(self, workflow_path: str, keyword_usage: Dict[str, Any]):
        """
        Save full keyword history (replaces existing).

        Args:
            workflow_path: Path to workflow JSON
            keyword_usage: Dict of keyword -> usage data
        """
        collection = self.db["keyword_history"]

        collection.update_one(
            {"workflow_path": workflow_path},
            {
                "$set": {
                    "keyword_usage": keyword_usage,
                    "updated_at": datetime.utcnow()
                }
            },
            upsert=True
        )

    def close(self):
        """Close database connection"""
        self.client.close()
