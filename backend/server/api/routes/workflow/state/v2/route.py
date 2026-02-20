"""Route handler for server GET /workflow/{id}/state/v2."""

from fastapi import APIRouter, Depends

from backend.workflow_engine.services.workflow.state import (
    WorkflowStateParams,
    WorkflowStateUseCase,
)

from .....dependencies import get_db, get_verified_workflow
from .policy import ServerWorkflowStateV2Policy

router = APIRouter(prefix="/workflow", tags=["state"])


@router.get("/{workflow_run_id}/state/v2")
async def get_workflow_state_v2(
    workflow_run_id: str,
    workflow: dict = Depends(get_verified_workflow),
    db=Depends(get_db),
):
    """Get current workflow state in hierarchical format including files."""

    del workflow
    use_case = WorkflowStateUseCase()
    policy = ServerWorkflowStateV2Policy()
    return use_case.run(
        db=db,
        params=WorkflowStateParams(workflow_run_id=workflow_run_id),
        policy=policy,
    )
