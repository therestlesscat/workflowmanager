"""Route handler for virtual POST /workflow/{id}/respond."""

import logging
from typing import Optional

from fastapi import APIRouter, Depends

from backend.db.virtual import VirtualDatabase
from backend.workflow_engine import WorkflowProcessor
from backend.workflow_engine.models import (
    ExecutionTarget,
    WorkflowStatus,
)
from backend.workflow_engine.services.workflow.respond import RespondWorkflowUseCase
from backend.virtual_server.api.models import (
    VirtualResponseContext,
    VirtualWorkflowResponse,
)

from ....dependencies import get_current_user_id
from .policy import VirtualRespondPolicy
from .schemas import VirtualRespondRequest

logger = logging.getLogger("workflow.virtual")

router = APIRouter(prefix="/workflow", tags=["workflow"])


@router.post("/{virtual_run_id}/respond", response_model=VirtualWorkflowResponse)
async def respond_virtual_module(
    virtual_run_id: str,
    request: VirtualRespondRequest,
    user_id: str = Depends(get_current_user_id),
):
    """Process response to a virtual interaction."""

    vdb: Optional[VirtualDatabase] = None

    try:
        vdb = VirtualDatabase(request.virtual_db)
        processor = WorkflowProcessor(vdb)

        target = ExecutionTarget(
            step_id=request.target_step_id,
            module_name=request.target_module_name,
        )
        policy = VirtualRespondPolicy(
            workflow=request.workflow,
            virtual_run_id=virtual_run_id,
            interaction_id=request.interaction_id,
            response=request.response,
            target=target,
            mock=request.mock,
            capabilities=request.capabilities,
        )
        use_case = RespondWorkflowUseCase()

        result = await use_case.run(
            db=vdb,
            processor=processor,
            request_user_id=user_id,
            policy=policy,
        )

        return VirtualWorkflowResponse(
            **result.model_dump(),
            context=VirtualResponseContext.build(
                virtual_run_id=virtual_run_id,
                db=vdb,
            ),
        )

    except Exception as e:
        logger.exception("Virtual respond failed: %s", e)
        return VirtualWorkflowResponse(
            workflow_run_id=virtual_run_id,
            status=WorkflowStatus.ERROR,
            error=str(e),
            result={
                "error_type": "execution_failed",
                "details": {"exception": str(e)},
            },
            context=VirtualResponseContext.build(
                virtual_run_id=virtual_run_id,
                db=vdb,
            )
            if vdb
            else VirtualResponseContext.build(virtual_run_id=virtual_run_id),
        )
