"""Policy-driven workflow state retrieval shared by API layers."""

from dataclasses import dataclass
from typing import Any, Dict, Protocol


@dataclass
class WorkflowStateParams:
    """Normalized inputs for workflow state retrieval."""

    workflow_run_id: str


class WorkflowStatePolicy(Protocol):
    """Policy contract for runtime-specific state response mapping."""

    def build_response(
        self,
        *,
        workflow_run_id: str,
        state: Dict[str, Any],
    ) -> Any:
        """Map retrieved state into endpoint-specific response shape."""


class WorkflowStateUseCase:
    """Shared state retrieval orchestration with pluggable response policy."""

    def run(
        self,
        *,
        db: Any,
        params: WorkflowStateParams,
        policy: WorkflowStatePolicy,
    ) -> Any:
        state = db.state_repo.get_full_workflow_state(params.workflow_run_id)
        return policy.build_response(
            workflow_run_id=params.workflow_run_id,
            state=state,
        )
