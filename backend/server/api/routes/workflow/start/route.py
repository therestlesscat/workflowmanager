"""Route handler for server POST /workflow/start."""

import logging
import time

from fastapi import APIRouter, Depends, HTTPException

from backend.workflow_engine.models import StartWorkflowRequest, WorkflowResponse
from backend.workflow_engine.services.workflow.start import StartWorkflowUseCase

from ....api_utils import resolve_workflow_from_content, set_api_keys_from_config
from ....dependencies import get_current_user_id, get_db, get_processor
from .policy import ServerStartPolicy

logger = logging.getLogger("workflow.api")

router = APIRouter(prefix="/workflow", tags=["execution"])


@router.post("/start", response_model=WorkflowResponse)
async def start_workflow(
    request: StartWorkflowRequest,
    db=Depends(get_db),
    processor=Depends(get_processor),
    user_id: str = Depends(get_current_user_id),
):
    """Start a new workflow with uploaded content."""

    start_time = time.time()
    logger.info(
        f"[API REQUEST] POST /workflow/start - project={request.project_name}, "
        f"force_new={request.force_new}, user_id={user_id}, "
        f"capabilities={request.capabilities}"
    )

    try:
        resolved_workflow, content_hash, source_type = resolve_workflow_from_content(
            request.workflow_content,
            request.workflow_entry_point,
        )
    except (ValueError, FileNotFoundError) as e:
        raise HTTPException(status_code=400, detail=str(e))

    ai_config = request.ai_config or {}
    set_api_keys_from_config(ai_config)

    policy = ServerStartPolicy(
        project_name=request.project_name,
        force_new=request.force_new,
        capabilities=request.capabilities,
        ai_config=ai_config,
        logger=logger,
    )
    use_case = StartWorkflowUseCase()

    try:
        result = await use_case.run(
            db=db,
            processor=processor,
            resolved_workflow=resolved_workflow,
            content_hash=content_hash,
            source_type=source_type,
            request_user_id=user_id,
            has_existing_state=True,
            policy=policy,
        )
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))

    workflow_template_name = resolved_workflow.get("workflow_id", "")
    logger.debug(
        f"[WORKFLOW] Resolved workflow: template={workflow_template_name}, "
        f"hash={content_hash[:20]}..., source={source_type}"
    )

    elapsed_ms = (time.time() - start_time) * 1000
    logger.info(
        f"[API RESPONSE] POST /workflow/start - status={result.status}, "
        f"workflow_run_id={result.workflow_run_id}, elapsed={elapsed_ms:.0f}ms"
    )

    return result
