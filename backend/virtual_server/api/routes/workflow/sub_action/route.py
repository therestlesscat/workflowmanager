"""Route handler for virtual POST /workflow/{id}/sub-action."""

import logging

from fastapi import APIRouter, Depends
from sse_starlette.sse import EventSourceResponse

from backend.db.virtual import VirtualDatabase
from backend.workflow_engine import WorkflowProcessor
from backend.workflow_engine.services.workflow.sub_action import SubActionWorkflowUseCase

from ....dependencies import get_current_user_id
from .policy import VirtualSubActionPolicy
from .schemas import VirtualSubActionRequest

logger = logging.getLogger("workflow.virtual")

router = APIRouter(prefix="/workflow", tags=["workflow"])


@router.post("/{virtual_run_id}/sub-action")
async def execute_virtual_sub_action(
    virtual_run_id: str,
    request: VirtualSubActionRequest,
    user_id: str = Depends(get_current_user_id),
):
    """Execute a sub-action in virtual context via shared SSE use case."""

    vdb = VirtualDatabase(request.virtual_db)
    processor = WorkflowProcessor(vdb)

    logger.info(
        "Virtual sub-action - run_id=%s, sub_action_id=%s, interaction=%s",
        virtual_run_id[:8] if virtual_run_id else "none",
        request.sub_action_id,
        request.interaction_id,
    )

    policy = VirtualSubActionPolicy(
        workflow=request.workflow,
        virtual_run_id=virtual_run_id,
        interaction_id=request.interaction_id,
        sub_action_id=request.sub_action_id,
        params=request.params,
        ai_config_override=request.ai_config,
        mock=request.mock,
    )
    use_case = SubActionWorkflowUseCase()

    async def event_generator():
        async for event in use_case.run_stream(
            db=vdb,
            processor=processor,
            request_user_id=user_id,
            policy=policy,
        ):
            yield event

    return EventSourceResponse(
        event_generator(),
        send_timeout=5,
        headers={"X-Accel-Buffering": "no"},
    )
