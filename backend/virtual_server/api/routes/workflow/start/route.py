"""Route handler for virtual POST /workflow/start."""

import hashlib
import json
import logging
from typing import Any, Dict, Optional

from fastapi import APIRouter, Depends

from backend.db.virtual import VirtualDatabase
from backend.workflow_engine import WorkflowProcessor
from backend.workflow_engine.models import (
    ExecutionTarget,
    VirtualWorkflowResponse,
    WorkflowStatus,
)
from backend.workflow_engine.services import StartWorkflowUseCase

from ....dependencies import get_current_user_id
from ..legacy import to_virtual_response
from .policy import VirtualStartPolicy
from .schemas import VirtualStartRequest

logger = logging.getLogger("workflow.virtual")

router = APIRouter(prefix="/workflow", tags=["workflow"])


def compute_content_hash(workflow: Dict[str, Any]) -> str:
    """Compute content hash for workflow."""

    content = json.dumps(workflow, sort_keys=True)
    return f"sha256:{hashlib.sha256(content.encode()).hexdigest()}"


@router.post("/start", response_model=VirtualWorkflowResponse)
async def start_virtual_module(
    request: VirtualStartRequest,
    user_id: str = Depends(get_current_user_id),
):
    """Start virtual execution of a module."""

    vdb: Optional[VirtualDatabase] = None
    virtual_run_id = ""

    try:
        vdb = VirtualDatabase(request.virtual_db)
        processor = WorkflowProcessor(vdb)

        target = ExecutionTarget(
            step_id=request.target_step_id,
            module_name=request.target_module_name,
        )
        policy = VirtualStartPolicy(
            target=target,
            mock=request.mock,
            capabilities=request.capabilities,
        )
        use_case = StartWorkflowUseCase()

        result = await use_case.run(
            db=vdb,
            processor=processor,
            resolved_workflow=request.workflow,
            content_hash=compute_content_hash(request.workflow),
            source_type="json",
            request_user_id=user_id,
            has_existing_state=request.virtual_db is not None,
            policy=policy,
        )

        virtual_run_id = result.workflow_run_id
        logger.info(
            "Virtual start - target: step_id=%s, module_name=%s, fresh=%s",
            request.target_step_id,
            request.target_module_name,
            request.virtual_db is None,
        )
        return to_virtual_response(result, vdb, virtual_run_id)

    except Exception as e:
        logger.exception("Virtual start failed: %s", e)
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
            state=vdb.state_repo.get_module_outputs(virtual_run_id)
            if vdb and virtual_run_id
            else None,
        )
