"""Policy implementation for virtual POST /workflow/{id}/sub-action."""

import hashlib
import json
from dataclasses import dataclass
from typing import Any, Dict

from backend.db.virtual import VIRTUAL_USER_ID
from backend.virtual_server.api.models import VirtualResponseContext
from backend.workflow_engine.services.workflow.sub_action import (
    SubActionExecutionParams,
    SubActionResolution,
)
from backend.workflow_engine.utils import sanitize_error_message

VIRTUAL_AI_CONFIG = {
    "provider": "openai",
    "model": "gpt-4o-mini",
}


def compute_content_hash(workflow: Dict[str, Any]) -> str:
    """Compute content hash for workflow payload."""

    content = json.dumps(workflow, sort_keys=True)
    return f"sha256:{hashlib.sha256(content.encode()).hexdigest()}"


@dataclass
class VirtualSubActionPolicy:
    """Virtual-specific policy for sub-action orchestration."""

    workflow: Dict[str, Any]
    virtual_run_id: str
    interaction_id: str
    sub_action_id: str
    params: Dict[str, Any]
    ai_config_override: Dict[str, Any] | None
    mock: bool

    def resolve(self, *, db: Any, request_user_id: str) -> SubActionResolution:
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

        db.workflow_runs.update_one(
            {"workflow_run_id": self.virtual_run_id},
            {"$set": {"current_workflow_version_id": version_id}},
        )

        return SubActionResolution(workflow_run_id=self.virtual_run_id)

    def build_execution_params(
        self,
        *,
        request_user_id: str,
        workflow_run_id: str,
    ) -> SubActionExecutionParams:
        del request_user_id
        ai_config = {**VIRTUAL_AI_CONFIG}
        if self.ai_config_override:
            ai_config.update(self.ai_config_override)

        return SubActionExecutionParams(
            workflow_run_id=workflow_run_id,
            interaction_id=self.interaction_id,
            sub_action_id=self.sub_action_id,
            params=self.params,
            ai_config=ai_config,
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
        if event_type == "complete":
            event_data["context"] = VirtualResponseContext.build(
                virtual_run_id=workflow_run_id,
                db=db,
            ).model_dump()
        return event_data

    def build_error_data(
        self,
        *,
        error: Exception,
        db: Any,
        workflow_run_id: str,
    ) -> Dict[str, Any]:
        del workflow_run_id
        return {
            "message": sanitize_error_message(str(error)),
            "context": VirtualResponseContext.build(
                virtual_run_id=self.virtual_run_id,
                db=db,
                include_state=False,
            ).model_dump(),
        }
