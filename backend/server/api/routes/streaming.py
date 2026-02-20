"""
SSE Streaming API routes.

Provides endpoints for streaming workflow execution and state updates.
"""

import json
import asyncio
import threading
import logging
from typing import Dict
from fastapi import APIRouter, Depends
from sse_starlette.sse import EventSourceResponse

from ..dependencies import get_processor, get_verified_workflow
from backend.server.utils import sanitize_error_message

# =============================================================================
# Shared Stream State
# =============================================================================

# Active workflow execution streams - for cancellation support
# Maps workflow_run_id -> threading.Event (set when cancelled)
# Using threading.Event because cancellation signal crosses from async to sync threads
active_streams: Dict[str, threading.Event] = {}

# Active state streams - for state polling cancellation
# Maps stream_key -> {last_state_hash, cancel_event}
active_state_streams: Dict[str, Dict] = {}
from backend.workflow_engine.models import (
    RespondRequest,
    CancelRequest,
)
from backend.db import DbEventType

logger = logging.getLogger('workflow.api')

router = APIRouter(prefix="/workflow", tags=["streaming"])


@router.get("/{workflow_run_id}/stream")
async def stream_workflow(
    workflow_run_id: str,
    workflow: dict = Depends(get_verified_workflow),
    processor = Depends(get_processor),
):
    """
    Stream workflow execution events via Server-Sent Events (SSE).

    This endpoint streams progress updates and results for an active workflow.
    Client disconnect will trigger cancellation of any in-progress API calls.

    Events:
    - started: Module execution began
    - progress: Token count / elapsed time update
    - interaction: User input needed (contains full InteractionRequest)
    - complete: Workflow/step completed
    - error: Error occurred
    - cancelled: Request was cancelled
    """

    logger.info(f"[SSE] Client connected for workflow {workflow_run_id[:8]}...")

    # Create cancellation event for this stream
    cancel_event = threading.Event()
    active_streams[workflow_run_id] = cancel_event

    async def event_generator():
        try:
            async for event in processor.execute_stream(workflow_run_id, cancel_event):
                if cancel_event.is_set():
                    yield {"event": "cancelled", "data": json.dumps({})}
                    break
                yield {"event": event.type.value, "data": json.dumps(event.data)}
        except asyncio.CancelledError:
            logger.info(f"[SSE] Client disconnected for workflow {workflow_run_id[:8]}...")
            cancel_event.set()
        except Exception as e:
            logger.error(f"[SSE] Error in stream for workflow {workflow_run_id[:8]}: {e}")
            yield {"event": "error", "data": json.dumps({"message": sanitize_error_message(str(e))})}
        finally:
            if workflow_run_id in active_streams:
                del active_streams[workflow_run_id]

    return EventSourceResponse(
        event_generator(),
        send_timeout=5,
        headers={"X-Accel-Buffering": "no"}  # Disable proxy buffering (nginx, cloudflare)
    )


@router.post("/{workflow_run_id}/stream/respond")
async def stream_respond(
    workflow_run_id: str,
    request: RespondRequest,
    workflow: dict = Depends(get_verified_workflow),
    processor = Depends(get_processor),
):
    """
    Respond to an interaction and stream the resulting execution.

    Combines respond + stream into a single SSE connection.
    Returns SSE stream with execution events.
    """

    logger.info(f"[SSE] Stream respond for workflow {workflow_run_id[:8]}..., interaction={request.interaction_id}")
    logger.info(f"[SSE] Response data: value={request.response.value}, selected_indices={request.response.selected_indices}, form_data={request.response.form_data}")
    if request.ai_config:
        logger.info(f"[SSE] ai_config override: {request.ai_config}")

    cancel_event = threading.Event()
    active_streams[workflow_run_id] = cancel_event

    async def event_generator():
        try:
            async for event in processor.respond_stream(
                workflow_run_id=workflow_run_id,
                interaction_id=request.interaction_id,
                response=request.response,
                ai_config=request.ai_config,
                cancel_event=cancel_event
            ):
                if cancel_event.is_set():
                    yield {"event": "cancelled", "data": json.dumps({})}
                    break
                logger.info(f"[SSE] Yielding event: {event.type.value}")
                yield {"event": event.type.value, "data": json.dumps(event.data)}
        except asyncio.CancelledError:
            logger.info(f"[SSE] Client disconnected (CancelledError) for workflow {workflow_run_id[:8]}...")
            cancel_event.set()
            logger.info(f"[SSE] cancel_event.set() called, is_set={cancel_event.is_set()}")
        except GeneratorExit:
            logger.info(f"[SSE] Client disconnected (GeneratorExit) for workflow {workflow_run_id[:8]}...")
            cancel_event.set()
            logger.info(f"[SSE] cancel_event.set() called, is_set={cancel_event.is_set()}")
        except Exception as e:
            logger.error(f"[SSE] Error in stream respond for workflow {workflow_run_id[:8]}: {e}")
            yield {"event": "error", "data": json.dumps({"message": sanitize_error_message(str(e))})}
        finally:
            logger.info(f"[SSE] Generator cleanup for workflow {workflow_run_id[:8]}, cancel_event.is_set={cancel_event.is_set()}")
            if workflow_run_id in active_streams:
                del active_streams[workflow_run_id]

    return EventSourceResponse(
        event_generator(),
        send_timeout=5,
        headers={"X-Accel-Buffering": "no"}  # Disable proxy buffering (nginx, cloudflare)
    )


@router.post("/{workflow_run_id}/cancel")
async def cancel_workflow(
    workflow_run_id: str,
    request: CancelRequest = CancelRequest(),
    workflow: dict = Depends(get_verified_workflow),
):
    """
    Cancel an active workflow execution.

    If the workflow has an active streaming connection, this will
    signal cancellation to abort any in-progress API calls.
    
    Request body is optional and accepts ai_config for API consistency.
    """
    # Request body is optional - ai_config not used for cancel but accepted for consistency
    # workflow is verified by get_verified_workflow dependency
    if workflow_run_id in active_streams:
        active_streams[workflow_run_id].set()
        logger.info(f"[SSE] Cancellation requested for workflow {workflow_run_id[:8]}...")
        return {"message": "Cancellation requested", "workflow_run_id": workflow_run_id}
    else:
        return {"message": "No active stream found", "workflow_run_id": workflow_run_id}


 
