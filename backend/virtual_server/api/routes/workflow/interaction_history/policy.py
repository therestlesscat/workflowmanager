"""Policy implementation for virtual POST /workflow/{id}/interaction-history."""

from dataclasses import dataclass
from typing import Any, Dict, List

from .schemas import CompletedInteraction, VirtualInteractionHistoryResponse


@dataclass
class VirtualInteractionHistoryPolicy:
    """Virtual-specific response mapping for interaction history."""

    def build_response(
        self,
        *,
        workflow_run_id: str,
        interactions: List[Dict[str, Any]],
        pending_data: Dict[str, Any] | None,
    ) -> VirtualInteractionHistoryResponse:
        del workflow_run_id
        return VirtualInteractionHistoryResponse(
            interactions=[
                CompletedInteraction(
                    interaction_id=i.get("interaction_id", ""),
                    request=i.get("request", {}),
                    response=i.get("response", {}),
                    step_id=i.get("step_id"),
                    module_name=i.get("module_name"),
                    timestamp=str(i.get("timestamp")) if i.get("timestamp") else None,
                )
                for i in interactions
            ],
            pending_interaction=pending_data,
        )
