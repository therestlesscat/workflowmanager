"""Policy implementation for server POST /workflow/{id}/sub-action."""

from dataclasses import dataclass
from typing import Any, Dict

from backend.workflow_engine.services.workflow.sub_action import (
    SubActionExecutionParams,
    SubActionResolution,
)
from backend.workflow_engine.utils import sanitize_error_message


@dataclass
class ServerSubActionPolicy:
    """Server-specific policy for sub-action orchestration."""

    workflow_run_id: str
    interaction_id: str
    sub_action_id: str
    params: Dict[str, Any]
    ai_config: Dict[str, Any] | None
    mock: bool

    def resolve(self, *, db: Any, request_user_id: str) -> SubActionResolution:
        del db, request_user_id
        return SubActionResolution(workflow_run_id=self.workflow_run_id)

    def build_execution_params(
        self,
        *,
        request_user_id: str,
        workflow_run_id: str,
    ) -> SubActionExecutionParams:
        del request_user_id
        return SubActionExecutionParams(
            workflow_run_id=workflow_run_id,
            interaction_id=self.interaction_id,
            sub_action_id=self.sub_action_id,
            params=self.params,
            ai_config=self.ai_config,
            mock_mode=self.mock,
        )

    def enrich_event_data(
        self,
        *,
        db: Any,
        workflow_run_id: str,
        event_type: str,
        event_data: Dict[str, Any],
    ) -> Dict[str, Any]:
        del db, workflow_run_id, event_type
        return event_data

    def build_error_data(
        self,
        *,
        error: Exception,
        db: Any,
        workflow_run_id: str,
    ) -> Dict[str, Any]:
        del db, workflow_run_id
        return {"message": sanitize_error_message(str(error))}
