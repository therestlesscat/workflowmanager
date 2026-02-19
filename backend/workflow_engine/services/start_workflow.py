"""Policy-driven start workflow use case shared by API layers."""

import asyncio
from dataclasses import dataclass
from typing import Any, Dict, List, Optional, Protocol


@dataclass
class StartVersionResolution:
    """Result of policy-managed version resolution for workflow start."""

    workflow_template_name: str
    version_id: Optional[str] = None
    early_response: Any = None


@dataclass
class StartExecutionParams:
    """Normalized arguments for processor.start_workflow."""

    project_name: str
    user_id: str
    ai_config: Dict[str, Any]
    force_new: bool
    capabilities: Optional[List[str]] = None
    target: Any = None
    mock_mode: bool = False


class StartWorkflowPolicy(Protocol):
    """Policy contract for server-specific and virtual-specific start logic."""

    def resolve_version(
        self,
        *,
        db: Any,
        resolved_workflow: Dict[str, Any],
        content_hash: str,
        source_type: str,
        request_user_id: str,
    ) -> StartVersionResolution:
        """Resolve source version ID or return early response."""

    def build_execution_params(
        self,
        *,
        request_user_id: str,
        has_existing_state: bool,
    ) -> StartExecutionParams:
        """Build processor execution parameters for this context."""


class StartWorkflowUseCase:
    """Shared start-workflow orchestration with pluggable policy behavior."""

    async def run(
        self,
        *,
        db: Any,
        processor: Any,
        resolved_workflow: Dict[str, Any],
        content_hash: str,
        source_type: str,
        request_user_id: str,
        has_existing_state: bool,
        policy: StartWorkflowPolicy,
    ) -> Any:
        resolution = policy.resolve_version(
            db=db,
            resolved_workflow=resolved_workflow,
            content_hash=content_hash,
            source_type=source_type,
            request_user_id=request_user_id,
        )

        if resolution.early_response is not None:
            return resolution.early_response

        if not resolution.version_id:
            raise ValueError("Policy did not return version_id for start workflow")

        params = policy.build_execution_params(
            request_user_id=request_user_id,
            has_existing_state=has_existing_state,
        )

        return await asyncio.to_thread(
            processor.start_workflow,
            version_id=resolution.version_id,
            project_name=params.project_name,
            workflow_template_name=resolution.workflow_template_name,
            user_id=params.user_id,
            ai_config=params.ai_config,
            force_new=params.force_new,
            capabilities=params.capabilities,
            target=params.target,
            mock_mode=params.mock_mode,
        )
