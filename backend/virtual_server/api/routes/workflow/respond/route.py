"""Route handler for virtual POST /workflow/respond."""

import logging
from typing import Optional

from fastapi import APIRouter, Depends

from backend.db.virtual import VirtualDatabase
from backend.workflow_engine import WorkflowProcessor
from backend.workflow_engine.models import (
    ExecutionTarget,
    VirtualWorkflowResponse,
    WorkflowStatus,
)
from backend.workflow_engine.services import RespondWorkflowUseCase

from ....dependencies import get_current_user_id
from ..legacy import to_virtual_response
from .policy import VirtualRespondPolicy
from .schemas import VirtualRespondRequest

logger = logging.getLogger("workflow.virtual")

router = APIRouter(prefix="/workflow", tags=["workflow"])


@router.post("/respond", response_model=VirtualWorkflowResponse)
async def respond_virtual_module(
    request: VirtualRespondRequest,
    user_id: str = Depends(get_current_user_id),
):
    """Process response to a virtual interaction."""

    virtual_run_id = request.virtual_run_id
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
            virtual_run_id=request.virtual_run_id,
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

        return to_virtual_response(result, vdb, virtual_run_id)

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
            virtual_run_id=virtual_run_id,
            virtual_db=vdb.export_state() if vdb else None,
            state=vdb.state_repo.get_module_outputs(virtual_run_id) if vdb else None,
        )
