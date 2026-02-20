"""Policy implementation for server GET /workflow/{id}/interaction-history."""

from dataclasses import dataclass
from typing import Any, Dict, List

from backend.workflow_engine.models import (
    ApiInteractionRequest,
    ApiInteractionType,
    CompletedInteraction,
    InteractionHistoryResponse,
)


@dataclass
class ServerInteractionHistoryPolicy:
    """Server-specific response mapping for interaction history."""

    def build_response(
        self,
        *,
        workflow_run_id: str,
        interactions: List[Dict[str, Any]],
        pending_data: Dict[str, Any] | None,
    ) -> InteractionHistoryResponse:
        pending_interaction = None
        if pending_data:
            try:
                pending_interaction = ApiInteractionRequest(
                    interaction_id=pending_data.get("interaction_id", ""),
                    interaction_type=ApiInteractionType(
                        pending_data.get("interaction_type", "text_input")
                    ),
                    title=pending_data.get("title", ""),
                    prompt=pending_data.get("prompt", ""),
                    description=pending_data.get("description", ""),
                    options=pending_data.get("options", []),
                    min_selections=pending_data.get("min_selections", 1),
                    max_selections=pending_data.get("max_selections", 1),
                    groups=pending_data.get("groups", {}),
                    display_data=pending_data.get("display_data", {}),
                    multiline=pending_data.get("multiline", False),
                    placeholder=pending_data.get("placeholder", ""),
                    default_value=pending_data.get("default_value", ""),
                    context=pending_data.get("context", {}),
                )
            except Exception:
                pending_interaction = None

        return InteractionHistoryResponse(
            workflow_run_id=workflow_run_id,
            interactions=[
                CompletedInteraction(
                    interaction_id=i.get("interaction_id", ""),
                    request=i.get("request", {}),
                    response=i.get("response", {}),
                    timestamp=i.get("timestamp"),
                    step_id=i.get("step_id"),
                    module_name=i.get("module_name"),
                )
                for i in interactions
            ],
            pending_interaction=pending_interaction,
        )
