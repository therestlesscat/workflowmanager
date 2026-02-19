"""Policy-driven respond workflow use case shared by API layers."""

import asyncio
from dataclasses import dataclass
from typing import Any, Dict, Protocol


@dataclass
class RespondExecutionParams:
    """Normalized arguments for processor.respond."""

    workflow_run_id: str
    interaction_id: str
    response: Any
    ai_config: Dict[str, Any]
    target: Any = None
    mock_mode: bool = False


class RespondWorkflowPolicy(Protocol):
    """Policy contract for server-specific and virtual-specific respond logic."""

    def prepare(self, *, db: Any, request_user_id: str) -> None:
        """Perform pre-respond updates required by this context."""

    def build_execution_params(self, *, request_user_id: str) -> RespondExecutionParams:
        """Build processor respond parameters for this context."""


class RespondWorkflowUseCase:
    """Shared respond-workflow orchestration with pluggable policy behavior."""

    async def run(
        self,
        *,
        db: Any,
        processor: Any,
        request_user_id: str,
        policy: RespondWorkflowPolicy,
    ) -> Any:
        policy.prepare(db=db, request_user_id=request_user_id)
        params = policy.build_execution_params(request_user_id=request_user_id)

        return await asyncio.to_thread(
            processor.respond,
            workflow_run_id=params.workflow_run_id,
            interaction_id=params.interaction_id,
            response=params.response,
            ai_config=params.ai_config,
            target=params.target,
            mock_mode=params.mock_mode,
        )
