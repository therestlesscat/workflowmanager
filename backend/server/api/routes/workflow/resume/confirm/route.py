"""Route handler for server POST /workflow/{id}/resume/confirm."""

import logging

from fastapi import APIRouter, Depends, HTTPException

from backend.workflow_engine.models import ResumeWorkflowRequest, WorkflowResponse
from backend.workflow_engine.services.workflow.resume.confirm import ResumeConfirmWorkflowUseCase

from .....api_utils import resolve_workflow_from_content, set_api_keys_from_config
from .....dependencies import get_db, get_processor, get_verified_workflow
from .policy import ServerResumeConfirmPolicy

logger = logging.getLogger("workflow.api")

router = APIRouter(prefix="/workflow", tags=["management"])


@router.post("/{workflow_run_id}/resume/confirm", response_model=WorkflowResponse)
async def confirm_resume_with_update(
    workflow_run_id: str,
    request: ResumeWorkflowRequest,
    workflow: dict = Depends(get_verified_workflow),
    db=Depends(get_db),
    processor=Depends(get_processor),
):
    """Confirm resume with updated workflow after version-change detection."""

    try:
        user_id = workflow.get("user_id")

        if not request.workflow_content:
            raise HTTPException(
                status_code=400,
                detail="workflow_content is required for confirm",
            )

        try:
            new_workflow, new_hash, source_type = resolve_workflow_from_content(
                request.workflow_content,
                request.workflow_entry_point,
            )
        except ValueError as e:
            raise HTTPException(status_code=400, detail=str(e))

        ai_config = request.ai_config or {}
        set_api_keys_from_config(ai_config)

        policy = ServerResumeConfirmPolicy(
            workflow_run_id=workflow_run_id,
            user_id=user_id,
            resolved_workflow=new_workflow,
            content_hash=new_hash,
            source_type=source_type,
            ai_config=ai_config,
            capabilities=request.capabilities,
            logger=logger,
        )
        use_case = ResumeConfirmWorkflowUseCase()
        result = await use_case.run(
            db=db,
            processor=processor,
            request_user_id=user_id,
            policy=policy,
        )

        logger.debug(
            f"[RESUME CONFIRM] Updated workflow {workflow_run_id} via shared use case"
        )
        return result

    except HTTPException:
        raise
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        logger.exception(
            f"[RESUME CONFIRM] Unexpected error confirming resume for {workflow_run_id}"
        )
        raise HTTPException(status_code=500, detail=f"Failed to confirm resume: {str(e)}")
