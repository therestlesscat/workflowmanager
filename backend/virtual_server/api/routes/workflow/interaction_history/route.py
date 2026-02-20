"""Route handler for virtual POST /workflow/{id}/interaction-history."""

import logging

from fastapi import APIRouter, Depends

from backend.db.virtual import VirtualDatabase
from backend.virtual_server.api.models import VirtualResponseContext
from backend.workflow_engine.services.workflow.interaction_history import (
    InteractionHistoryParams,
    InteractionHistoryUseCase,
)

from ....dependencies import get_current_user_id
from .policy import VirtualInteractionHistoryPolicy
from .schemas import VirtualInteractionHistoryRequest, VirtualInteractionHistoryResponse

logger = logging.getLogger("workflow.virtual")

router = APIRouter(prefix="/workflow", tags=["workflow"])


@router.post(
    "/{virtual_run_id}/interaction-history",
    response_model=VirtualInteractionHistoryResponse,
)
async def get_virtual_interaction_history(
    virtual_run_id: str,
    request: VirtualInteractionHistoryRequest,
    user_id: str = Depends(get_current_user_id),
):
    """Get interaction history from virtual database."""

    del user_id
    try:
        vdb = VirtualDatabase(request.virtual_db)
        use_case = InteractionHistoryUseCase()
        policy = VirtualInteractionHistoryPolicy()
        response = use_case.run(
            db=vdb,
            params=InteractionHistoryParams(workflow_run_id=virtual_run_id),
            policy=policy,
        )
        return response.model_copy(
            update={
                "context": VirtualResponseContext.build(
                    virtual_run_id=virtual_run_id,
                    virtual_db=request.virtual_db,
                    include_state=False,
                )
            }
        )

    except Exception as e:
        logger.exception("Virtual interaction-history failed: %s", e)
        return VirtualInteractionHistoryResponse(
            interactions=[],
            pending_interaction=None,
            context=VirtualResponseContext.build(
                virtual_run_id=virtual_run_id,
                virtual_db=request.virtual_db,
                include_state=False,
            ),
        )
