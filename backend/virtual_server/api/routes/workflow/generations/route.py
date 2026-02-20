"""Route handler for virtual POST /workflow/generations."""

import logging

from fastapi import APIRouter, Depends

from backend.db.virtual import VirtualDatabase
from backend.workflow_engine.services import (
    InteractionGenerationsParams,
    InteractionGenerationsUseCase,
)

from ....dependencies import get_current_user_id
from .policy import VirtualInteractionGenerationsPolicy
from .schemas import VirtualGenerationsRequest, VirtualGenerationsResponse

logger = logging.getLogger("workflow.virtual")

router = APIRouter(prefix="/workflow", tags=["workflow"])


@router.post("/generations", response_model=VirtualGenerationsResponse)
async def get_virtual_generations(
    request: VirtualGenerationsRequest,
    user_id: str = Depends(get_current_user_id),
):
    """Get generations for an interaction in virtual context."""

    del user_id
    try:
        vdb = VirtualDatabase(request.virtual_db)
        use_case = InteractionGenerationsUseCase()
        policy = VirtualInteractionGenerationsPolicy()
        generations = use_case.run(
            db=vdb,
            params=InteractionGenerationsParams(
                interaction_id=request.interaction_id,
                content_type=request.content_type,
                workflow_run_id=request.virtual_run_id,
            ),
            policy=policy,
        )
        return VirtualGenerationsResponse(generations=generations)

    except Exception as e:
        logger.exception("Virtual generations failed: %s", e)
        return VirtualGenerationsResponse(generations=[])
