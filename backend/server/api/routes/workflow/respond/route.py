"""Route handler for server POST /workflow/respond."""

import json
import logging
import time

from fastapi import APIRouter, Depends
from fastapi.responses import Response

from backend.workflow_engine.models import RespondRequest
from backend.workflow_engine.services.workflow.respond import RespondWorkflowUseCase

from ....api_utils import summarize_response
from ....dependencies import get_current_user_id, get_db, get_processor
from .policy import ServerRespondPolicy

logger = logging.getLogger("workflow.api")

router = APIRouter(prefix="/workflow", tags=["execution"])


@router.post("/respond")
async def respond_to_interaction(
    request: RespondRequest,
    db=Depends(get_db),
    processor=Depends(get_processor),
    user_id: str = Depends(get_current_user_id),
):
    """Respond to a pending interaction."""

    start_time = time.time()
    response_summary = summarize_response(request.response)
    logger.info(
        "[API REQUEST] POST /workflow/respond - "
        f"workflow={request.workflow_run_id[:8]}..., "
        f"interaction={request.interaction_id}, response={response_summary}"
    )

    policy = ServerRespondPolicy(
        workflow_run_id=request.workflow_run_id,
        interaction_id=request.interaction_id,
        response=request.response,
        ai_config=request.ai_config or {},
    )
    use_case = RespondWorkflowUseCase()
    result = await use_case.run(
        db=db,
        processor=processor,
        request_user_id=user_id,
        policy=policy,
    )

    response_dict = result.model_dump()
    json_str = json.dumps(response_dict)
    elapsed_ms = (time.time() - start_time) * 1000
    logger.info(
        f"[API RESPONSE] POST /workflow/respond - "
        f"status={result.status}, elapsed={elapsed_ms:.0f}ms"
    )

    return Response(content=json_str, media_type="application/json")
