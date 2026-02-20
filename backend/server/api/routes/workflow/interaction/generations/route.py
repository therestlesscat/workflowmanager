"""Route handler for server interaction generations endpoint."""

from fastapi import APIRouter, Depends, Query

from backend.workflow_engine.services.workflow.interaction.generations import (
    InteractionGenerationsParams,
    InteractionGenerationsUseCase,
)

from .....dependencies import get_db, get_verified_workflow
from .policy import ServerInteractionGenerationsPolicy

router = APIRouter(prefix="/workflow", tags=["streaming"])


@router.get("/{workflow_run_id}/interaction/{interaction_id}/generations")
async def get_interaction_generations(
    workflow_run_id: str,
    interaction_id: str,
    content_type: str = Query(
        ...,
        description="Content type to filter by (e.g., 'image', 'video')",
    ),
    workflow: dict = Depends(get_verified_workflow),
    db=Depends(get_db),
):
    """Get all generations for an interaction."""

    del workflow
    use_case = InteractionGenerationsUseCase()
    policy = ServerInteractionGenerationsPolicy()
    generations = use_case.run(
        db=db,
        params=InteractionGenerationsParams(
            interaction_id=interaction_id,
            content_type=content_type,
            workflow_run_id=workflow_run_id,
        ),
        policy=policy,
    )
    return {"generations": generations}
