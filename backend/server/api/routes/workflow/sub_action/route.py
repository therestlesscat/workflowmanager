"""Route handler for server POST /workflow/{id}/sub-action."""

import logging

from fastapi import APIRouter, Depends
from sse_starlette.sse import EventSourceResponse

from backend.workflow_engine.models import SubActionRequest
from backend.workflow_engine.services.workflow.sub_action import SubActionWorkflowUseCase

from ....dependencies import get_db, get_processor, get_current_user_id, get_verified_workflow
from .policy import ServerSubActionPolicy

logger = logging.getLogger("workflow.api")

router = APIRouter(prefix="/workflow", tags=["streaming"])


@router.post("/{workflow_run_id}/sub-action")
async def execute_sub_action(
    workflow_run_id: str,
    request: SubActionRequest,
    workflow: dict = Depends(get_verified_workflow),
    db=Depends(get_db),
    processor=Depends(get_processor),
    user_id: str = Depends(get_current_user_id),
):
    """Execute a sub-action via shared SSE use case."""

    del workflow
    logger.info(
        f"[SubAction] Request for workflow {workflow_run_id[:8]}..., "
        f"sub_action_id={request.sub_action_id}, interaction={request.interaction_id}"
    )
    if request.ai_config:
        logger.info(f"[SubAction] ai_config override: {request.ai_config}")

    policy = ServerSubActionPolicy(
        workflow_run_id=workflow_run_id,
        interaction_id=request.interaction_id,
        sub_action_id=request.sub_action_id,
        params=request.params,
        ai_config=request.ai_config,
        mock=request.mock,
    )
    use_case = SubActionWorkflowUseCase()

    async def event_generator():
        async for event in use_case.run_stream(
            db=db,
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
