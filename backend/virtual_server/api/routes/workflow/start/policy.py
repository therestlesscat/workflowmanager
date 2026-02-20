"""Policy implementation for virtual POST /workflow/start."""

from dataclasses import dataclass

from backend.db.virtual import VIRTUAL_USER_ID
from backend.workflow_engine.models import ExecutionTarget
from backend.workflow_engine.services.workflow.start import (
    StartExecutionParams,
    StartVersionResolution,
)

VIRTUAL_AI_CONFIG = {
    "provider": "openai",
    "model": "gpt-4o-mini",
}


@dataclass
class VirtualStartPolicy:
    """Virtual-specific policy for /workflow/start orchestration."""

    target: ExecutionTarget
    mock: bool
    capabilities: list[str]

    def resolve_version(
        self,
        *,
        db,
        resolved_workflow: dict,
        content_hash: str,
        source_type: str,
        request_user_id: str,
    ) -> StartVersionResolution:
        del request_user_id
        workflow_template_name = resolved_workflow.get("workflow_id", "virtual")
        version_id, _, _ = db.version_repo.process_and_store_workflow_versions(
            resolved_workflow=resolved_workflow,
            content_hash=content_hash,
            source_type=source_type,
            workflow_template_name=workflow_template_name,
            user_id=VIRTUAL_USER_ID,
        )
        return StartVersionResolution(
            workflow_template_name=workflow_template_name,
            version_id=version_id,
        )

    def build_execution_params(
        self,
        *,
        request_user_id: str,
        has_existing_state: bool,
    ) -> StartExecutionParams:
        del request_user_id
        return StartExecutionParams(
            project_name="virtual_project",
            user_id=VIRTUAL_USER_ID,
            ai_config=VIRTUAL_AI_CONFIG,
            force_new=not has_existing_state,
            capabilities=self.capabilities,
            target=self.target,
            mock_mode=self.mock,
        )
