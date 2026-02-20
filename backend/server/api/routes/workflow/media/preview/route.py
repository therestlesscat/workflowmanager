"""Route handler for server POST /workflow/{id}/media/preview."""

import logging

from fastapi import APIRouter, Depends, HTTPException

from backend.providers.media.base import GenerationError
from backend.workflow_engine.models import MediaPreviewRequest
from backend.workflow_engine.services.workflow.media.preview import (
    MediaPreviewParams,
    MediaPreviewUseCase,
)

from .....dependencies import get_verified_workflow
from .policy import MediaPreviewResponse, ServerMediaPreviewPolicy

logger = logging.getLogger("workflow.api")

router = APIRouter(prefix="/workflow", tags=["media"])


@router.post("/{workflow_run_id}/media/preview", response_model=MediaPreviewResponse)
async def get_media_preview(
    workflow_run_id: str,
    request: MediaPreviewRequest,
    workflow: dict = Depends(get_verified_workflow),
):
    """Get preview information for a media generation configuration."""

    del workflow_run_id
    del workflow
    use_case = MediaPreviewUseCase()
    policy = ServerMediaPreviewPolicy()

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
        logger.error("[Media] Preview calculation failed: %s", e)
        raise HTTPException(
            status_code=500,
            detail=f"Failed to calculate preview: {str(e)}",
        )
