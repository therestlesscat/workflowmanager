"""Policy implementation for virtual POST /workflow/{id}/respond."""

import hashlib
import json
from dataclasses import dataclass
import logging
from typing import Any

from backend.db.virtual import VIRTUAL_USER_ID
from backend.workflow_engine.models import ExecutionTarget
from backend.workflow_engine.services.workflow.respond import RespondExecutionParams

VIRTUAL_AI_CONFIG = {
    "provider": "openai",
    "model": "gpt-4o-mini",
}
logger = logging.getLogger("workflow.virtual")


def _serialize_candidate(candidate: dict[str, Any]) -> dict[str, Any]:
    """Serialize resolved candidate version for diagnostics logging."""

    return {
        "workflow_version_id": candidate.get("workflow_version_id"),
        "version_type": candidate.get("version_type"),
        "requires": candidate.get("requires", []),
        "parent_workflow_version_id": candidate.get("parent_workflow_version_id"),
    }

def compute_content_hash(workflow: dict) -> str:
    """Compute content hash for workflow payload."""

    content = json.dumps(workflow, sort_keys=True)
    return f"sha256:{hashlib.sha256(content.encode()).hexdigest()}"


@dataclass
class VirtualRespondPolicy:
    """Virtual-specific policy for /workflow/{id}/respond orchestration."""

    workflow: dict
    virtual_run_id: str
    interaction_id: str
    response: object
    target: ExecutionTarget
    mock: bool
    capabilities: list[str]

    def prepare(self, *, db, request_user_id: str) -> None:
        del request_user_id
        workflow_template_name = self.workflow.get("workflow_id", "virtual")
        content_hash = compute_content_hash(self.workflow)

        source_version_id, template_id, has_execution_groups = db.version_repo.process_and_store_workflow_versions(
            resolved_workflow=self.workflow,
            content_hash=content_hash,
            source_type="json",
            workflow_template_name=workflow_template_name,
            user_id=VIRTUAL_USER_ID,
        )
        resolved_candidates = list(
            db.version_repo.workflow_versions.find(
                {
                    "parent_workflow_version_id": source_version_id,
                    "version_type": "resolved",
                }
            )
        )
        logger.info(
            "[VIRTUAL RESPOND] version_resolution_input "
            "workflow_template_name=%s source_version_id=%s template_id=%s "
            "has_execution_groups=%s capabilities=%s resolved_candidate_count=%s",
            workflow_template_name,
            source_version_id,
            template_id,
            has_execution_groups,
            self.capabilities,
            len(resolved_candidates),
        )
        logger.info(
            "[VIRTUAL RESPOND] resolved_candidates=%s",
            [_serialize_candidate(c) for c in resolved_candidates],
        )

        selected_version = db.version_repo.get_version_for_capabilities(
            source_version_id,
            self.capabilities,
        )
        if not selected_version:
            raise ValueError(
                f"No suitable version found for capabilities: {self.capabilities}"
            )

        active_version_id = selected_version.get("workflow_version_id")
        if not active_version_id:
            raise ValueError("Selected workflow version is missing workflow_version_id")

        db.workflow_runs.update_one(
            {"workflow_run_id": self.virtual_run_id},
            {"$set": {"current_workflow_version_id": active_version_id}},
        )
        db.workflow_repo.add_version_history_entry(
            workflow_run_id=self.virtual_run_id,
            workflow_version_id=source_version_id,
        )

    def build_execution_params(self, *, request_user_id: str) -> RespondExecutionParams:
        del request_user_id
        return RespondExecutionParams(
            workflow_run_id=self.virtual_run_id,
            interaction_id=self.interaction_id,
            response=self.response,
            ai_config=VIRTUAL_AI_CONFIG,
            target=self.target,
            mock_mode=self.mock,
        )
