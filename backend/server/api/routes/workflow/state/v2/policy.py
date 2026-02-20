"""Policy implementation for server GET /workflow/{id}/state/v2."""

from dataclasses import dataclass
from typing import Any, Dict


@dataclass
class ServerWorkflowStateV2Policy:
    """Server-specific response mapping for full workflow state."""

    def build_response(
        self,
        *,
        workflow_run_id: str,
        state: Dict[str, Any],
    ) -> Dict[str, Any]:
        return {
            "workflow_run_id": workflow_run_id,
            "state": state,
        }
