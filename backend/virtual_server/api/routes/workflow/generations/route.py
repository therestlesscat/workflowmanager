"""Route handler for virtual POST /workflow/{id}/interaction/{id}/generations."""

import logging

from fastapi import APIRouter, Depends

from backend.db.virtual import VirtualDatabase
from backend.virtual_server.api.models import VirtualResponseContext
from backend.workflow_engine.services.workflow.interaction.generations import (
    InteractionGenerationsParams,
    InteractionGenerationsUseCase,
)

from ....dependencies import get_current_user_id
from .policy import VirtualInteractionGenerationsPolicy
from .schemas import VirtualGenerationsRequest, VirtualGenerationsResponse

logger = logging.getLogger("workflow.virtual")

router = APIRouter(prefix="/workflow", tags=["workflow"])


@router.post(
    "/{virtual_run_id}/interaction/{interaction_id}/generations",
    response_model=VirtualGenerationsResponse,
)
async def get_virtual_generations(
    virtual_run_id: str,
    interaction_id: str,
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
                interaction_id=interaction_id,
                content_type=request.content_type,
                workflow_run_id=virtual_run_id,
            ),
            policy=policy,
        )
        return VirtualGenerationsResponse(
            generations=generations,
            context=VirtualResponseContext.build(
                virtual_run_id=virtual_run_id,
                virtual_db=request.virtual_db,
                include_state=False,
            ),
        )

    except Exception as e:
        logger.exception("Virtual generations failed: %s", e)
        return VirtualGenerationsResponse(
            generations=[],
            context=VirtualResponseContext.build(
                virtual_run_id=virtual_run_id,
                virtual_db=request.virtual_db,
                include_state=False,
            ),
        )
