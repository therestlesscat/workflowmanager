"""
State Repository - Module output and state reconstruction.

Handles:
- Module output retrieval from events
- Hierarchical state reconstruction
- Workflow position tracking
"""

import logging
from datetime import datetime
from typing import Dict, Any, List, Optional, Tuple, Union

from pymongo import ASCENDING, DESCENDING
from pymongo.database import Database
from pymongo.collection import Collection

from .base import BaseRepository

logger = logging.getLogger(__name__)


class StateRepository(BaseRepository):
    """
    Repository for reconstructing workflow state from events.

    This repository provides methods for querying and reconstructing
    state from the event log, respecting branch lineage.
    """

    def __init__(self, db: Database):
        super().__init__(db)
        self.events: Collection = db.events
        self.branches: Collection = db.branches
        self.workflow_runs: Collection = db.workflow_runs

    def get_branch_lineage(self, branch_id: str) -> List[Tuple[str, Optional[str]]]:
        """
        Get branch lineage from root to specified branch.

        Returns list of (branch_id, cutoff_event_id) tuples.
        """
        branch = self.branches.find_one({"branch_id": branch_id})
        if not branch:
            return []

        if "lineage" in branch:
            return [
                (entry["branch_id"], entry.get("cutoff_event_id"))
                for entry in branch["lineage"]
            ]

        # Fallback for old format
        lineage = []
        current = branch
        while current:
            lineage.append(current)
            parent_id = current.get("parent_branch_id")
            current = self.branches.find_one({"branch_id": parent_id}) if parent_id else None

        lineage.reverse()
        result = []
        for i, br in enumerate(lineage):
            cutoff = lineage[i + 1].get("parent_event_id") if i < len(lineage) - 1 else None
            result.append((br["branch_id"], cutoff))

        return result

    def get_current_branch_id(self, workflow_run_id: str) -> Optional[str]:
        """Get the current branch ID for a workflow."""
        workflow = self.workflow_runs.find_one(
            {"workflow_run_id": workflow_run_id},
            {"current_branch_id": 1}
        )
        return workflow.get("current_branch_id") if workflow else None

    def get_lineage_events(
        self,
        workflow_run_id: str,
        branch_id: str = None,
        event_type: Union[str, List[str]] = None,
    ) -> List[Dict[str, Any]]:
        """
        Get all events in the branch lineage, respecting cutoffs.

        Args:
            workflow_run_id: Workflow ID
            branch_id: Branch to get lineage for (defaults to current branch)
            event_type: Optional filter - single event type or list of types

        Returns:
            List of events in chronological order
        """
        if branch_id is None:
            branch_id = self.get_current_branch_id(workflow_run_id)

        if not branch_id:
            return []

        lineage = self.get_branch_lineage(branch_id)
        if not lineage:
            return []

        # Build $or conditions for each branch with its cutoff
        or_conditions = []
        for br_id, cutoff_event_id in lineage:
            condition = {"branch_id": br_id}
            if cutoff_event_id:
                condition["event_id"] = {"$lte": cutoff_event_id}
            or_conditions.append(condition)

        query = {"workflow_run_id": workflow_run_id, "$or": or_conditions}

        # Filter by event type(s)
        if event_type:
            if isinstance(event_type, list):
                type_values = [
                    et.value if hasattr(et, 'value') else et
                    for et in event_type
                ]
                query["event_type"] = {"$in": type_values}
            else:
                query["event_type"] = event_type.value if hasattr(event_type, 'value') else event_type

        return list(self.events.find(query).sort("event_id", ASCENDING))

    def get_module_outputs(
        self, workflow_run_id: str, branch_id: str = None
    ) -> Dict[str, Any]:
        """
        Reconstruct all module outputs by replaying MODULE_COMPLETED events.

        Returns dict containing:
        - Raw module outputs keyed by module_name
        - State-mapped values keyed by their state keys
        """
        events = self.get_lineage_events(
            workflow_run_id=workflow_run_id,
            branch_id=branch_id,
            event_type="module_completed",
        )

        outputs = {}
        for event in events:
            module_name = event.get("module_name")
            data = event.get("data", {})

            if module_name:
                outputs[module_name] = data

                # Extract state-mapped values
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

        Each level includes _metadata.node_type for client-side node identification.
        """
        events = self.get_lineage_events(
            workflow_run_id=workflow_run_id,
            branch_id=branch_id,
            event_type=[
                "interaction_requested",
                "interaction_response",
                "module_completed",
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

            if not module_name:
                continue

            # Initialize step if needed
            if step_id not in result["steps"]:
                result["steps"][step_id] = {"_metadata": {"node_type": "step"}}

            # Initialize module if needed
            if module_name not in result["steps"][step_id]:
                result["steps"][step_id][module_name] = {"_metadata": {"node_type": "module"}}

            # Add metadata to event data
            data_with_metadata = {
                "_metadata": {"node_type": "event_data", "event_type": event_type},
                **data,
            }

            # Store data under appropriate key
            if event_type == "interaction_requested":
                result["steps"][step_id][module_name]["interaction_requested"] = data_with_metadata
            elif event_type == "interaction_response":
                result["steps"][step_id][module_name]["interaction_response"] = data_with_metadata
            elif event_type == "module_completed":
                result["steps"][step_id][module_name]["module_completed"] = data_with_metadata

                # Extract state-mapped values
                state_mapped = data.get("_state_mapped")
                if state_mapped:
                    for state_key, value in state_mapped.items():
                        result["state_mapped"][state_key] = value

        return result

    def get_module_output(
        self, workflow_run_id: str, module_name: str
    ) -> Optional[Dict[str, Any]]:
        """Get the latest output from a specific module."""
        query = {
            "workflow_run_id": workflow_run_id,
            "event_type": "module_completed",
            "module_name": module_name,
        }
        event = self.events.find_one(query, sort=[("timestamp", DESCENDING)])
        return event.get("data") if event else None

    def get_step_outputs(self, workflow_run_id: str, step_id: str) -> Dict[str, Any]:
        """Get all module outputs for a specific step."""
        query = {
            "workflow_run_id": workflow_run_id,
            "event_type": "module_completed",
            "step_id": step_id,
        }
        events = self.events.find(query).sort("timestamp", ASCENDING)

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

        Returns:
            {
                "current_step": "step_id" or None,
                "current_module_index": int,
                "completed_steps": ["step1", "step2", ...],
                "pending_interaction": {...} or None
            }
        """
        lineage_events = self.get_lineage_events(workflow_run_id, branch_id)

        # Extract step completed events
        completed_steps = []
        for event in lineage_events:
            if event.get("event_type") == "step_completed":
                step_id = event.get("step_id")
                if step_id:
                    completed_steps.append(step_id)

        # Find the most recent STEP_STARTED event
        step_started = None
        for event in reversed(lineage_events):
            if event.get("event_type") == "step_started":
                step_started = event
                break

        current_step = None
        current_module_index = 0

        if step_started:
            step_id = step_started.get("step_id")
            if step_id not in completed_steps:
                current_step = step_id
                step_started_event_id = step_started.get("event_id")

                # Count completed modules in current step
                for event in lineage_events:
                    if event.get("event_id", "") > step_started_event_id:
                        if (
                            event.get("event_type") == "module_completed"
                            and event.get("step_id") == step_id
                        ):
                            current_module_index += 1

        # Check for pending interaction
        pending_interaction = None
        interaction_requested = None
        interaction_response = None

        for event in reversed(lineage_events):
            if event.get("event_type") == "interaction_requested" and not interaction_requested:
                interaction_requested = event
            if event.get("event_type") == "interaction_response" and not interaction_response:
                interaction_response = event
            if interaction_requested and interaction_response:
                break

        if interaction_requested:
            req_id = interaction_requested.get("event_id", "")
            resp_id = interaction_response.get("event_id", "") if interaction_response else ""

            if not interaction_response or resp_id < req_id:
                pending_interaction = interaction_requested.get("data")

        return {
            "current_step": current_step,
            "current_module_index": current_module_index,
            "completed_steps": completed_steps,
            "pending_interaction": pending_interaction,
        }

    def get_interaction_history(
        self, workflow_run_id: str, branch_id: str = None
    ) -> List[Dict[str, Any]]:
        """
        Get completed interaction history for a workflow.

        Returns list of completed interactions with request/response pairs.
        """
        lineage_events = self.get_lineage_events(workflow_run_id, branch_id)

        requests: Dict[str, Dict[str, Any]] = {}
        responses: Dict[str, Dict[str, Any]] = {}

        for event in lineage_events:
            event_type = event.get("event_type")
            data = event.get("data", {})
            interaction_id = data.get("interaction_id")

            if not interaction_id:
                continue

            if event_type == "interaction_requested":
                requests[interaction_id] = {"event": event, "data": data}
            elif event_type == "interaction_response":
                responses[interaction_id] = {"event": event, "data": data}

        # Build completed interactions
        completed = []
        for interaction_id, req_info in requests.items():
            if interaction_id in responses:
                resp_info = responses[interaction_id]
                req_event = req_info["event"]
                resp_event = resp_info["event"]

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

        completed.sort(key=lambda x: x.get("timestamp") or datetime.min)
        return completed

    def get_retry_context(
        self, workflow_run_id: str, target_module: str
    ) -> Dict[str, Any]:
        """
        Get context for a retry operation.

        Builds a conversation history from all previous responses and retry feedback.
        """
        import json

        conversation_history = []

        # Get all MODULE_COMPLETED events for target module
        module_query = {
            "workflow_run_id": workflow_run_id,
            "event_type": "module_completed",
            "module_name": target_module,
        }
        module_completed_events = list(
            self.events.find(module_query).sort("timestamp", ASCENDING)
        )

        # Get all RETRY_REQUESTED events for target module
        retry_query = {
            "workflow_run_id": workflow_run_id,
            "event_type": "retry_requested",
            "data.target_module": target_module,
        }
        retry_events = list(self.events.find(retry_query).sort("timestamp", ASCENDING))

        # Build conversation history by interleaving
        for i, completed_event in enumerate(module_completed_events):
            response_data = completed_event.get("data", {})
            response_content = response_data.get("response") or response_data.get("response_text")

            if response_content:
                if isinstance(response_content, (dict, list)):
                    response_content = json.dumps(response_content, indent=2)
                conversation_history.append(
                    {"role": "assistant", "content": str(response_content)}
                )

            # Find retry feedback after this completion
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
                                {"role": "user", "content": f"FEEDBACK FROM USER: {feedback}"}
                            )

        latest_feedback = retry_events[-1].get("data", {}).get("feedback") if retry_events else None

        logger.info(f"[RETRY_CONTEXT] Built conversation_history with {len(conversation_history)} messages")
        return {
            "conversation_history": conversation_history,
            "feedback": latest_feedback,
        }
