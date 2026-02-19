"""Policy-driven sub-action streaming use case shared by API layers."""

import json
from dataclasses import dataclass
from typing import Any, AsyncIterator, Dict, Optional, Protocol

from backend.workflow_engine.utils import sanitize_error_message


@dataclass
class SubActionResolution:
    """Resolved workflow run context for sub-action execution."""

    workflow_run_id: str


@dataclass
class SubActionExecutionParams:
    """Normalized arguments for SubActionHandler.execute_sub_action."""

    workflow_run_id: str
    interaction_id: str
    sub_action_id: str
    params: Dict[str, Any]
    ai_config: Optional[Dict[str, Any]]
    mock_mode: bool


class SubActionWorkflowPolicy(Protocol):
    """Policy contract for server-specific and virtual-specific sub-action logic."""

    def resolve(self, *, db: Any, request_user_id: str) -> SubActionResolution:
        """Resolve run/version context before executing sub-action."""

    def build_execution_params(
        self,
        *,
        request_user_id: str,
        workflow_run_id: str,
    ) -> SubActionExecutionParams:
        """Build sub-action execution parameters for this context."""

    def enrich_event_data(
        self,
        *,
        db: Any,
        workflow_run_id: str,
        event_type: str,
        event_data: Dict[str, Any],
    ) -> Dict[str, Any]:
        """Enrich streamed event payload for this context."""

    def build_error_data(
        self,
        *,
        error: Exception,
        db: Any,
        workflow_run_id: str,
    ) -> Dict[str, Any]:
        """Build error payload for this context."""


class SubActionWorkflowUseCase:
    """Shared sub-action SSE orchestration with pluggable policy behavior."""

    async def run_stream(
        self,
        *,
        db: Any,
        processor: Any,
        request_user_id: str,
        policy: SubActionWorkflowPolicy,
    ) -> AsyncIterator[Dict[str, str]]:
        resolution = policy.resolve(db=db, request_user_id=request_user_id)
        params = policy.build_execution_params(
            request_user_id=request_user_id,
            workflow_run_id=resolution.workflow_run_id,
        )

        try:
            async for event in processor.sub_action_handler.execute_sub_action(
                workflow_run_id=params.workflow_run_id,
                interaction_id=params.interaction_id,
                sub_action_id=params.sub_action_id,
                params=params.params,
                ai_config=params.ai_config,
                mock_mode=params.mock_mode,
            ):
                data = policy.enrich_event_data(
                    db=db,
                    workflow_run_id=params.workflow_run_id,
                    event_type=event.type.value,
                    event_data=dict(event.data),
                )
                yield {
                    "event": event.type.value,
                    "data": json.dumps(data),
                }
        except Exception as e:
            error_data = policy.build_error_data(
                error=e,
                db=db,
                workflow_run_id=params.workflow_run_id,
            )
            if "message" not in error_data:
                error_data["message"] = sanitize_error_message(str(e))
            yield {
                "event": "error",
                "data": json.dumps(error_data),
            }
