"""Policy-driven resume-confirm workflow use case shared by API layers."""

import asyncio
from dataclasses import dataclass
from typing import Any, Dict, List, Optional, Protocol


@dataclass
class ResumeConfirmResolution:
    """Resolved source version and run identity for resume-confirm."""

    workflow_run_id: str
    version_id: Optional[str] = None
    early_response: Any = None


@dataclass
class ResumeConfirmExecutionParams:
    """Normalized arguments for processor.resume_workflow_with_update."""

    user_id: str
    ai_config: Dict[str, Any]
    capabilities: List[str]
    target: Any = None
    mock_mode: bool = False


class ResumeConfirmWorkflowPolicy(Protocol):
    """Policy contract for server-specific and virtual-specific resume-confirm logic."""

    def resolve(self, *, db: Any, request_user_id: str) -> ResumeConfirmResolution:
        """Resolve workflow run and source version, or return early response."""

    def build_execution_params(
        self,
        *,
        request_user_id: str,
    ) -> ResumeConfirmExecutionParams:
        """Build processor execution parameters for this context."""


class ResumeConfirmWorkflowUseCase:
    """Shared resume-confirm orchestration with pluggable policy behavior."""

    async def run(
        self,
        *,
        db: Any,
        processor: Any,
        request_user_id: str,
        policy: ResumeConfirmWorkflowPolicy,
    ) -> Any:
        resolution = policy.resolve(db=db, request_user_id=request_user_id)

        if resolution.early_response is not None:
            return resolution.early_response

        if not resolution.version_id:
            raise ValueError("Policy did not return version_id for resume-confirm")
        if not resolution.workflow_run_id:
            raise ValueError("Policy did not return workflow_run_id for resume-confirm")

        params = policy.build_execution_params(request_user_id=request_user_id)

        return await asyncio.to_thread(
            processor.resume_workflow_with_update,
            workflow_run_id=resolution.workflow_run_id,
            version_id=resolution.version_id,
            user_id=params.user_id,
            ai_config=params.ai_config,
            capabilities=params.capabilities,
            target=params.target,
            mock_mode=params.mock_mode,
        )
