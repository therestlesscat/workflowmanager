"""Route handler for virtual POST /workflow/{id}/resume/confirm."""

import logging
from typing import Optional

from fastapi import APIRouter, Depends

from backend.db.virtual import VirtualDatabase
from backend.workflow_engine import WorkflowProcessor
from backend.workflow_engine.models import (
    ExecutionTarget,
    WorkflowStatus,
)
from backend.workflow_engine.services.workflow.resume.confirm import ResumeConfirmWorkflowUseCase
from backend.virtual_server.api.models import (
    VirtualResponseContext,
    VirtualWorkflowResponse,
)

from .....dependencies import get_current_user_id
from .policy import VirtualResumeConfirmPolicy
from .schemas import VirtualResumeConfirmRequest

logger = logging.getLogger("workflow.virtual")

router = APIRouter(prefix="/workflow", tags=["workflow"])

@router.post("/{virtual_run_id}/resume/confirm", response_model=VirtualWorkflowResponse)
async def resume_confirm_virtual(
    virtual_run_id: str,
    request: VirtualResumeConfirmRequest,
    user_id: str = Depends(get_current_user_id),
):
    """Resume virtual workflow with updated workflow and execute to target."""

    vdb: Optional[VirtualDatabase] = None
    response_virtual_run_id = virtual_run_id

    try:
        vdb = VirtualDatabase(request.virtual_db)

        collection_names = vdb.db.list_collection_names()
        workflow_runs_count = vdb.workflow_runs.count_documents({})
        logger.info(
            "Virtual resume/confirm - imported db has collections=%s, workflow_runs_count=%d",
            collection_names,
            workflow_runs_count,
        )

        target = ExecutionTarget(
            step_id=request.target_step_id,
            module_name=request.target_module_name,
        )

        logger.info(
            "Virtual resume/confirm - target: step_id=%s, module_name=%s",
            request.target_step_id,
            request.target_module_name,
        )

        processor = WorkflowProcessor(vdb)
        policy = VirtualResumeConfirmPolicy(
            workflow=request.workflow,
            expected_virtual_run_id=virtual_run_id,
            target=target,
            mock=request.mock,
            capabilities=request.capabilities,
        )
        use_case = ResumeConfirmWorkflowUseCase()
        result = await use_case.run(
            db=vdb,
            processor=processor,
            request_user_id=user_id,
            policy=policy,
        )

        response_virtual_run_id = result.workflow_run_id

        return VirtualWorkflowResponse(
            **result.model_dump(),
            context=VirtualResponseContext.build(
                virtual_run_id=response_virtual_run_id,
                db=vdb,
            ),
        )

    except ValueError as e:
        logger.exception("Virtual resume/confirm failed: %s", e)
        return VirtualWorkflowResponse(
            workflow_run_id=virtual_run_id,
            status=WorkflowStatus.ERROR,
            error=str(e),
            result={
                "error_type": "execution_failed",
                "details": {"exception": str(e)},
            },
            context=VirtualResponseContext.build(
                virtual_run_id=response_virtual_run_id,
                db=vdb,
            )
            if vdb
            else VirtualResponseContext.build(virtual_run_id=response_virtual_run_id),
        )

    except Exception as e:
        logger.exception("Virtual resume/confirm failed: %s", e)
        return VirtualWorkflowResponse(
            workflow_run_id=response_virtual_run_id,
            status=WorkflowStatus.ERROR,
            error=str(e),
            result={
                "error_type": "execution_failed",
                "details": {"exception": str(e)},
            },
            context=VirtualResponseContext.build(
                virtual_run_id=response_virtual_run_id,
                db=vdb,
            )
            if vdb
            else VirtualResponseContext.build(virtual_run_id=response_virtual_run_id),
        )
