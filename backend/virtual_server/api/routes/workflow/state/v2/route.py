"""Route handler for virtual POST /workflow/{id}/state/v2."""

import logging

from fastapi import APIRouter, Depends

from backend.db.virtual import VirtualDatabase
from backend.workflow_engine.services import WorkflowStateParams, WorkflowStateUseCase

from .....dependencies import get_current_user_id
from .policy import VirtualWorkflowStateV2Policy
from .schemas import VirtualStateV2Request, VirtualStateV2Response

logger = logging.getLogger("workflow.virtual")

router = APIRouter(prefix="/workflow", tags=["workflow"])


@router.post("/{virtual_run_id}/state/v2", response_model=VirtualStateV2Response)
async def get_virtual_state_v2(
    virtual_run_id: str,
    request: VirtualStateV2Request,
    user_id: str = Depends(get_current_user_id),
):
    """Get workflow state from virtual database in v2 shape."""

    del user_id
    try:
        vdb = VirtualDatabase(request.virtual_db)
        use_case = WorkflowStateUseCase()
        policy = VirtualWorkflowStateV2Policy()
        return use_case.run(
            db=vdb,
            params=WorkflowStateParams(workflow_run_id=virtual_run_id),
            policy=policy,
        )
    except Exception as e:
        logger.exception("Virtual state failed: %s", e)
        return VirtualStateV2Response(workflow_run_id=virtual_run_id, state={})
