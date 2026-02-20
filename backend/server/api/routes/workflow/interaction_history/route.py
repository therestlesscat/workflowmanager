"""Route handler for server GET /workflow/{id}/interaction-history."""

from fastapi import APIRouter, Depends

from backend.workflow_engine.models import InteractionHistoryResponse
from backend.workflow_engine.services.workflow.interaction_history import (
    InteractionHistoryParams,
    InteractionHistoryUseCase,
)

from ....dependencies import get_db, get_verified_workflow
from .policy import ServerInteractionHistoryPolicy

router = APIRouter(prefix="/workflow", tags=["management"])


@router.get("/{workflow_run_id}/interaction-history", response_model=InteractionHistoryResponse)
async def get_interaction_history(
    workflow_run_id: str,
    workflow: dict = Depends(get_verified_workflow),
    db=Depends(get_db),
):
    """Get interaction history for a workflow."""

    del workflow
    use_case = InteractionHistoryUseCase()
    policy = ServerInteractionHistoryPolicy()
    return use_case.run(
        db=db,
        params=InteractionHistoryParams(workflow_run_id=workflow_run_id),
        policy=policy,
    )
