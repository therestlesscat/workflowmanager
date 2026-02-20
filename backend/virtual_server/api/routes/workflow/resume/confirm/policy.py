"""Policy implementation for virtual POST /workflow/{id}/resume/confirm."""

import hashlib
import json
from dataclasses import dataclass

from backend.db.virtual import VIRTUAL_USER_ID
from backend.workflow_engine.models import ExecutionTarget
from backend.workflow_engine.services.workflow.resume.confirm import (
    ResumeConfirmExecutionParams,
    ResumeConfirmResolution,
)

VIRTUAL_AI_CONFIG = {
    "provider": "openai",
    "model": "gpt-4o-mini",
}


def compute_content_hash(workflow: dict) -> str:
    """Compute content hash for workflow payload."""

    content = json.dumps(workflow, sort_keys=True)
    return f"sha256:{hashlib.sha256(content.encode()).hexdigest()}"


@dataclass
class VirtualResumeConfirmPolicy:
    """Virtual-specific policy for resume-confirm orchestration."""

    workflow: dict
    expected_virtual_run_id: str
    target: ExecutionTarget
    mock: bool
    capabilities: list[str]

    def resolve(self, *, db, request_user_id: str) -> ResumeConfirmResolution:
        del request_user_id

        workflow_template_name = self.workflow.get("workflow_id", "virtual")
        content_hash = compute_content_hash(self.workflow)

        version_id, _, _ = db.version_repo.process_and_store_workflow_versions(
            resolved_workflow=self.workflow,
            content_hash=content_hash,
            source_type="json",
            workflow_template_name=workflow_template_name,
            user_id=VIRTUAL_USER_ID,
        )

        existing_run = db.workflow_runs.find_one({})
        if not existing_run:
            raise ValueError("No workflow run found in virtual_db")

        virtual_run_id = existing_run.get("workflow_run_id", "")
        if not virtual_run_id:
            raise ValueError("workflow_run_id missing in virtual_db")
        if virtual_run_id != self.expected_virtual_run_id:
            raise ValueError(
                "virtual_run_id mismatch between URL and virtual_db contents"
            )

        return ResumeConfirmResolution(
            workflow_run_id=virtual_run_id,
            version_id=version_id,
        )

    def build_execution_params(
        self,
        *,
        request_user_id: str,
    ) -> ResumeConfirmExecutionParams:
        del request_user_id
        return ResumeConfirmExecutionParams(
            user_id=VIRTUAL_USER_ID,
            ai_config=VIRTUAL_AI_CONFIG,
            capabilities=self.capabilities,
            target=self.target,
            mock_mode=self.mock,
        )
