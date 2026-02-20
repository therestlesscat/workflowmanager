"""Policy implementation for server POST /workflow/{id}/resume/confirm."""

from dataclasses import dataclass
from typing import Any

from backend.workflow_engine.services.workflow.resume.confirm import (
    ResumeConfirmExecutionParams,
    ResumeConfirmResolution,
)


@dataclass
class ServerResumeConfirmPolicy:
    """Server-specific policy for resume-confirm orchestration."""

    workflow_run_id: str
    user_id: str
    resolved_workflow: dict
    content_hash: str
    source_type: str
    ai_config: dict
    capabilities: list[str]
    logger: Any

    def resolve(self, *, db, request_user_id: str) -> ResumeConfirmResolution:
        del request_user_id

        workflow_template_name = self.resolved_workflow.get("workflow_id")
        if not workflow_template_name:
            raise ValueError("Workflow JSON missing 'workflow_id' field")

        version_id, _, is_new = db.version_repo.process_and_store_workflow_versions(
            resolved_workflow=self.resolved_workflow,
            content_hash=self.content_hash,
            source_type=self.source_type,
            workflow_template_name=workflow_template_name,
            user_id=self.user_id,
        )
        self.logger.debug(
            f"[RESUME CONFIRM] Created/got version: {version_id}, is_new={is_new}"
        )

        return ResumeConfirmResolution(
            workflow_run_id=self.workflow_run_id,
            version_id=version_id,
        )

    def build_execution_params(
        self,
        *,
        request_user_id: str,
    ) -> ResumeConfirmExecutionParams:
        del request_user_id
        return ResumeConfirmExecutionParams(
            user_id=self.user_id,
            ai_config=self.ai_config,
            capabilities=self.capabilities,
        )
