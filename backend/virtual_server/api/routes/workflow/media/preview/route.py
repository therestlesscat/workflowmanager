"""Route handler for virtual POST /workflow/{id}/media/preview."""

import logging

from fastapi import APIRouter, Depends, HTTPException

from backend.providers.media.base import GenerationError
from backend.workflow_engine.services.workflow.media.preview import (
    MediaPreviewParams,
    MediaPreviewUseCase,
)

from .....dependencies import get_current_user_id
from .policy import VirtualMediaPreviewPolicy
from .schemas import VirtualMediaPreviewRequest, VirtualMediaPreviewResponse

logger = logging.getLogger("workflow.virtual")

router = APIRouter(prefix="/workflow", tags=["workflow"])


@router.post("/{virtual_run_id}/media/preview", response_model=VirtualMediaPreviewResponse)
async def get_virtual_media_preview(
    virtual_run_id: str,
    request: VirtualMediaPreviewRequest,
    user_id: str = Depends(get_current_user_id),
):
    """Get preview information for media generation in virtual context."""

    del user_id
    use_case = MediaPreviewUseCase()
    policy = VirtualMediaPreviewPolicy(virtual_run_id=virtual_run_id)

    try:
        return use_case.run(
            params=MediaPreviewParams(
                provider=request.provider,
                action_type=request.action_type,
                params=request.params,
            ),
            policy=policy,
        )
    except (ValueError, GenerationError) as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        logger.exception("Virtual media preview failed: %s", e)
        raise HTTPException(
            status_code=500,
            detail=f"Failed to calculate preview: {str(e)}",
        )
