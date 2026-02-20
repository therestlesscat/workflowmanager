"""Policy implementation for server POST /workflow/start."""

from dataclasses import dataclass
from typing import Any

from backend.workflow_engine.models import WorkflowResponse, WorkflowStatus
from backend.workflow_engine.services.workflow.start import (
    StartExecutionParams,
    StartVersionResolution,
)

from ....workflow_diff_utils import compute_workflow_diff


@dataclass
class ServerStartPolicy:
    """Server-specific policy for /workflow/start orchestration."""

    project_name: str
    force_new: bool
    capabilities: list[str]
    ai_config: dict
    logger: Any

    def resolve_version(
        self,
        *,
        db,
        resolved_workflow: dict,
        content_hash: str,
        source_type: str,
        request_user_id: str,
    ) -> StartVersionResolution:
        workflow_template_name = resolved_workflow.get("workflow_id")
        if not workflow_template_name:
            raise ValueError("Workflow JSON missing 'workflow_id' field")

        existing_version = db.version_repo.get_latest_source_version(
            workflow_template_name,
            request_user_id,
        )
        if existing_version:
            existing_hash = existing_version.get("content_hash")
            if existing_hash == content_hash:
                version_id = existing_version.get("workflow_version_id")
                self.logger.debug(
                    f"[WORKFLOW] Found existing version with same hash: {version_id}"
                )
                return StartVersionResolution(
                    workflow_template_name=workflow_template_name,
                    version_id=version_id,
                )

            old_workflow = existing_version.get("resolved_workflow", {})
            diff = compute_workflow_diff(old_workflow, resolved_workflow)
            self.logger.debug(f"[WORKFLOW] Version change detected: {diff['summary']}")
            return StartVersionResolution(
                workflow_template_name=workflow_template_name,
                early_response=WorkflowResponse(
                    workflow_run_id="",
                    status=WorkflowStatus.CREATED,
                    message="Workflow version changed - confirmation required",
                    result={
                        "requires_confirmation": True,
                        "version_diff": diff,
                        "old_hash": existing_hash,
                        "new_hash": content_hash,
                    },
                ),
            )

        version_id, _, _ = db.version_repo.process_and_store_workflow_versions(
            resolved_workflow=resolved_workflow,
            content_hash=content_hash,
            source_type=source_type,
            workflow_template_name=workflow_template_name,
            user_id=request_user_id,
        )
        self.logger.debug(f"[WORKFLOW] Created new version: {version_id}")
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
        del has_existing_state
        return StartExecutionParams(
            project_name=self.project_name,
            user_id=request_user_id,
            ai_config=self.ai_config,
            force_new=self.force_new,
            capabilities=self.capabilities,
        )
