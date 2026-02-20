"""Policy-driven interaction history use case shared by API layers."""

from dataclasses import dataclass
from typing import Any, Dict, List, Protocol


@dataclass
class InteractionHistoryParams:
    """Normalized inputs for interaction history retrieval."""

    workflow_run_id: str


class InteractionHistoryPolicy(Protocol):
    """Policy contract for runtime-specific response mapping."""

    def build_response(
        self,
        *,
        workflow_run_id: str,
        interactions: List[Dict[str, Any]],
        pending_data: Dict[str, Any] | None,
    ) -> Any:
        """Map retrieved interaction history into endpoint response shape."""


class InteractionHistoryUseCase:
    """Shared interaction history retrieval with pluggable response policy."""

    def run(
        self,
        *,
        db: Any,
        params: InteractionHistoryParams,
        policy: InteractionHistoryPolicy,
    ) -> Any:
        interactions = db.state_repo.get_interaction_history(params.workflow_run_id)
        position = db.state_repo.get_workflow_position(params.workflow_run_id)
        pending_data = position.get("pending_interaction")
        return policy.build_response(
            workflow_run_id=params.workflow_run_id,
            interactions=interactions,
            pending_data=pending_data,
        )
