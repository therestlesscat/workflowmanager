"""Policy implementation for virtual POST /workflow/{id}/state/v2."""

from dataclasses import dataclass
from typing import Any, Dict

from .schemas import VirtualStateV2Response


@dataclass
class VirtualWorkflowStateV2Policy:
    """Virtual-specific response mapping for full workflow state."""

    def build_response(
        self,
        *,
        workflow_run_id: str,
        state: Dict[str, Any],
    ) -> VirtualStateV2Response:
        return VirtualStateV2Response(
            workflow_run_id=workflow_run_id,
            state=state,
        )
