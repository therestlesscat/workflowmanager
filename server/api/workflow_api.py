"""
Workflow REST API - FastAPI routes for workflow execution.

Endpoints:
- POST /workflow/start - Start or resume a workflow
- POST /workflow/respond - Respond to an interaction
- POST /workflow/retry - Retry a module with feedback
- GET /workflow/{id}/status - Get workflow status
- GET /workflow/{id}/events - Get workflow events
- DELETE /workflow/{id} - Delete a workflow
"""

import os
import json
import time
import asyncio
import threading
import logging
from datetime import datetime, timedelta
from typing import Optional, Dict
from fastapi import FastAPI, HTTPException, Query, Header, Depends
from fastapi.middleware.cors import CORSMiddleware
from sse_starlette.sse import EventSourceResponse

# Configure logger for API
logger = logging.getLogger('workflow.api')

from .models import (
    StartWorkflowRequest,
    RespondRequest,
    RetryRequest,
    WorkflowResponse,
    WorkflowStatusResponse,
    EventsResponse,
    EventResponse,
    WorkflowStatus,
    WorkflowProgress,
    SSEEventType,
    SSEEvent,
)
from .database_provider import DatabaseProvider
from .workflow_processor import WorkflowProcessor


# =============================================================================
# App Configuration
# =============================================================================

app = FastAPI(
    title="Workflow API",
    description="REST API for stateless workflow execution with MongoDB event sourcing",
    version="1.0.0"
)

# CORS middleware for web clients
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Database and processor - initialized on startup
db: Optional[DatabaseProvider] = None
processor: Optional[WorkflowProcessor] = None

# Active streaming requests - for cancellation support
# Maps workflow_id -> threading.Event (set when cancelled)
# Using threading.Event because cancellation signal crosses from async to sync threads
active_streams: Dict[str, threading.Event] = {}


@app.on_event("startup")
async def startup():
    """Initialize database connection and processor on startup"""
    global db, processor

    # Get MongoDB connection from environment or use default
    mongo_uri = os.environ.get("MONGODB_URI", "mongodb://localhost:27017")
    db_name = os.environ.get("MONGODB_DATABASE", "workflow_db")

    db = DatabaseProvider(connection_string=mongo_uri, database_name=db_name)
    processor = WorkflowProcessor(db)


@app.on_event("shutdown")
async def shutdown():
    """Close database connection on shutdown"""
    global db
    if db:
        db.close()


# =============================================================================
# Authentication
# =============================================================================

async def get_current_user_id(
    x_access_key: Optional[str] = Header(None, alias="X-Access-Key")
) -> str:
    """
    Get user_id from access key header.

    Args:
        x_access_key: Access key from X-Access-Key header

    Returns:
        user_id

    Raises:
        HTTPException: If access key is missing or invalid
    """
    if not x_access_key:
        raise HTTPException(
            status_code=401,
            detail="Missing X-Access-Key header"
        )

    if not db:
        raise HTTPException(status_code=503, detail="Service not initialized")

    user = db.get_user_by_access_key(x_access_key)
    if not user:
        raise HTTPException(
            status_code=401,
            detail="Invalid access key"
        )

    return user["user_id"]


# =============================================================================
# API Router
# =============================================================================

from fastapi import APIRouter
router = APIRouter(prefix="/workflow", tags=["workflow"])


@router.post("/start", response_model=WorkflowResponse)
async def start_workflow(
    request: StartWorkflowRequest,
    user_id: str = Depends(get_current_user_id)
):
    """
    Start a new workflow or resume an existing one.

    If a workflow already exists for the project_path, it will be resumed
    unless force_new=true is specified.

    Returns:
    - If workflow needs input: status=awaiting_input with interaction_request
    - If workflow completes: status=completed with result
    - If error: status=error with error message
    """
    start_time = time.time()
    logger.info(f"[API REQUEST] POST /workflow/start - project={request.project_path}, force_new={request.force_new}, user_id={user_id}")

    if not processor:
        raise HTTPException(status_code=503, detail="Service not initialized")

    # Load AI config if path provided
    ai_config = {}
    ai_config_path = None
    if request.ai_config_path:
        ai_config = _load_ai_config(request.ai_config_path)
        ai_config_path = os.path.abspath(request.ai_config_path)

    result = await asyncio.to_thread(
        processor.start_workflow,
        project_path=request.project_path,
        workflow_path=request.workflow_path,
        user_id=user_id,
        workflow_name=request.workflow_name,
        ai_config=ai_config,
        ai_config_path=ai_config_path,
        force_new=request.force_new
    )

    elapsed_ms = (time.time() - start_time) * 1000
    logger.info(f"[API RESPONSE] POST /workflow/start - status={result.status}, workflow_id={result.workflow_id}, elapsed={elapsed_ms:.0f}ms")

    return result


@router.get("/check")
async def check_existing_workflow(project_path: str = Query(..., description="Project path to check")):
    """
    Check if an active workflow exists for a project path.

    Returns:
    - exists: True if an active workflow exists
    - workflow_id: ID of the existing workflow (if exists)
    - status: Current status of the workflow (if exists)
    - current_step: Current step name (if exists)
    - current_module: Current module name (if exists)
    """
    if not db:
        raise HTTPException(status_code=503, detail="Service not initialized")

    workflow = db.get_workflow_by_project(project_path)
    if workflow:
        return {
            "exists": True,
            "workflow_id": workflow.get("workflow_id"),
            "status": workflow.get("status"),
            "current_step": workflow.get("current_step"),
            "current_module": workflow.get("current_module"),
            "created_at": workflow.get("created_at"),
            "updated_at": workflow.get("updated_at")
        }
    return {"exists": False}


@router.post("/respond")  # Removed response_model to skip Pydantic validation
async def respond_to_interaction(request: RespondRequest):
    """
    Respond to a pending interaction.

    The interaction_id must match the pending interaction's ID.

    Returns the next workflow state (may be another interaction or completion).
    """
    start_time = time.time()

    # Log request - summarize response content
    response_summary = _summarize_response(request.response)
    logger.info(f"[API REQUEST] POST /workflow/respond - workflow={request.workflow_id[:8]}..., interaction={request.interaction_id}, response={response_summary}")

    if not processor:
        raise HTTPException(status_code=503, detail="Service not initialized")

    result = await asyncio.to_thread(
        processor.respond,
        workflow_id=request.workflow_id,
        interaction_id=request.interaction_id,
        response=request.response
    )

    # Convert to dict and serialize
    response_dict = result.model_dump()
    json_str = json.dumps(response_dict)

    elapsed_ms = (time.time() - start_time) * 1000
    logger.info(f"[API RESPONSE] POST /workflow/respond - status={result.status}, elapsed={elapsed_ms:.0f}ms")

    from fastapi.responses import Response
    return Response(content=json_str, media_type="application/json")


@router.post("/retry", response_model=WorkflowResponse)
async def retry_module(request: RetryRequest):
    """
    Retry a specific module with optional feedback.

    The target_module should be the module name (from 'name' field in workflow config).
    Feedback will be included in the API call to guide regeneration.
    """
    start_time = time.time()
    feedback_summary = request.feedback[:50] + "..." if request.feedback and len(request.feedback) > 50 else request.feedback
    logger.info(f"[API REQUEST] POST /workflow/retry - workflow={request.workflow_id[:8]}..., target={request.target_module}, feedback={feedback_summary}")

    if not processor:
        raise HTTPException(status_code=503, detail="Service not initialized")

    result = await asyncio.to_thread(
        processor.retry,
        workflow_id=request.workflow_id,
        target_module=request.target_module,
        feedback=request.feedback
    )

    elapsed_ms = (time.time() - start_time) * 1000
    logger.info(f"[API RESPONSE] POST /workflow/retry - status={result.status}, elapsed={elapsed_ms:.0f}ms")

    return result


# =============================================================================
# SSE Streaming Endpoints
# =============================================================================

from fastapi.responses import StreamingResponse

@router.get("/{workflow_id}/stream")
async def stream_workflow(workflow_id: str):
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
    if not processor:
        raise HTTPException(status_code=503, detail="Service not initialized")

    workflow = db.get_workflow(workflow_id)
    if not workflow:
        raise HTTPException(status_code=404, detail="Workflow not found")

    logger.info(f"[SSE] Client connected for workflow {workflow_id[:8]}...")

    # Create cancellation event for this stream
    # Using threading.Event because it needs to be visible across async/sync boundary
    cancel_event = threading.Event()
    active_streams[workflow_id] = cancel_event

    async def event_generator():
        try:
            # Get events from processor's streaming execution
            async for event in processor.execute_stream(workflow_id, cancel_event):
                if cancel_event.is_set():
                    yield {"event": "cancelled", "data": json.dumps({})}
                    break
                yield {"event": event.type.value, "data": json.dumps(event.data)}
        except asyncio.CancelledError:
            # Client disconnected
            logger.info(f"[SSE] Client disconnected for workflow {workflow_id[:8]}...")
            cancel_event.set()  # Signal cancellation to processor
        except Exception as e:
            logger.error(f"[SSE] Error in stream for workflow {workflow_id[:8]}: {e}")
            yield {"event": "error", "data": json.dumps({"message": str(e)})}
        finally:
            # Cleanup
            if workflow_id in active_streams:
                del active_streams[workflow_id]

    return EventSourceResponse(
        event_generator(),
        send_timeout=5  # Timeout for sending events - helps detect hung connections
    )


@router.post("/{workflow_id}/stream/respond")
async def stream_respond(workflow_id: str, request: RespondRequest):
    """
    Respond to an interaction and stream the resulting execution.

    Combines respond + stream into a single SSE connection.
    Returns SSE stream with execution events.
    """
    import time
    t_start = time.time()
    logger.info(f"[SSE TIMING] stream_respond called at t=0ms")

    if not processor:
        raise HTTPException(status_code=503, detail="Service not initialized")

    t_after_processor_check = time.time()
    logger.info(f"[SSE TIMING] processor check: {(t_after_processor_check - t_start)*1000:.0f}ms")

    workflow = db.get_workflow(workflow_id)
    t_after_db = time.time()
    logger.info(f"[SSE TIMING] db.get_workflow: {(t_after_db - t_after_processor_check)*1000:.0f}ms")

    if not workflow:
        raise HTTPException(status_code=404, detail="Workflow not found")

    logger.info(f"[SSE] Stream respond for workflow {workflow_id[:8]}..., interaction={request.interaction_id}")

    # Create cancellation event for this stream
    # Using threading.Event because it needs to be visible across async/sync boundary
    cancel_event = threading.Event()
    active_streams[workflow_id] = cancel_event

    async def event_generator():
        try:
            # Process the response and stream execution
            async for event in processor.respond_stream(
                workflow_id=workflow_id,
                interaction_id=request.interaction_id,
                response=request.response,
                cancel_event=cancel_event
            ):
                if cancel_event.is_set():
                    yield {"event": "cancelled", "data": json.dumps({})}
                    break
                yield {"event": event.type.value, "data": json.dumps(event.data)}
        except asyncio.CancelledError:
            logger.info(f"[SSE] Client disconnected (CancelledError) for workflow {workflow_id[:8]}...")
            cancel_event.set()
            logger.info(f"[SSE] cancel_event.set() called, is_set={cancel_event.is_set()}")
        except GeneratorExit:
            logger.info(f"[SSE] Client disconnected (GeneratorExit) for workflow {workflow_id[:8]}...")
            cancel_event.set()
            logger.info(f"[SSE] cancel_event.set() called, is_set={cancel_event.is_set()}")
        except Exception as e:
            logger.error(f"[SSE] Error in stream respond for workflow {workflow_id[:8]}: {e}")
            yield {"event": "error", "data": json.dumps({"message": str(e)})}
        finally:
            logger.info(f"[SSE] Generator cleanup for workflow {workflow_id[:8]}, cancel_event.is_set={cancel_event.is_set()}")
            if workflow_id in active_streams:
                del active_streams[workflow_id]

    return EventSourceResponse(
        event_generator(),
        send_timeout=5  # Timeout for sending events - helps detect hung connections
    )


@router.post("/{workflow_id}/cancel")
async def cancel_workflow(workflow_id: str):
    """
    Cancel an active workflow execution.

    If the workflow has an active streaming connection, this will
    signal cancellation to abort any in-progress API calls.
    """
    if workflow_id in active_streams:
        active_streams[workflow_id].set()
        logger.info(f"[SSE] Cancellation requested for workflow {workflow_id[:8]}...")
        return {"message": "Cancellation requested", "workflow_id": workflow_id}
    else:
        return {"message": "No active stream found", "workflow_id": workflow_id}


# =============================================================================
# State Streaming Endpoints
# =============================================================================

# Track active state stream connections for incremental updates
# Maps workflow_id -> {"last_state_hash": str, "cancel_event": threading.Event}
active_state_streams: Dict[str, Dict] = {}


@router.get("/{workflow_id}/state")
async def get_workflow_state(workflow_id: str):
    """
    Get current workflow state (all module outputs and state-mapped values).

    Returns the complete state as a dictionary.
    """
    if not db:
        raise HTTPException(status_code=503, detail="Service not initialized")

    workflow = db.get_workflow(workflow_id)
    if not workflow:
        raise HTTPException(status_code=404, detail="Workflow not found")

    # Get all module outputs (includes state-mapped values)
    state = db.get_module_outputs(workflow_id)

    return {
        "workflow_id": workflow_id,
        "state": state
    }


@router.get("/{workflow_id}/state/stream")
async def stream_workflow_state(
    workflow_id: str,
    poll_interval: float = Query(1.0, description="Polling interval in seconds")
):
    """
    Stream workflow state updates via Server-Sent Events (SSE).

    On connect: sends full state snapshot (state_snapshot event)
    On changes: sends incremental updates (state_update event) with changed keys

    The client should maintain a local copy of state and apply updates.

    Events:
    - state_snapshot: Full state (on connect and periodically for sync)
    - state_update: Changed keys only (when state changes)
    - error: Error occurred
    """
    if not db:
        raise HTTPException(status_code=503, detail="Service not initialized")

    workflow = db.get_workflow(workflow_id)
    if not workflow:
        raise HTTPException(status_code=404, detail="Workflow not found")

    logger.info(f"[STATE STREAM] Client connected for workflow {workflow_id[:8]}...")

    # Create tracking for this stream
    cancel_event = threading.Event()
    stream_key = f"state_{workflow_id}"
    active_state_streams[stream_key] = {
        "last_state_hash": None,
        "cancel_event": cancel_event
    }

    def _compute_state_hash(state: dict) -> str:
        """Compute a hash of state for change detection."""
        import hashlib
        state_str = json.dumps(state, sort_keys=True, default=str)
        return hashlib.md5(state_str.encode()).hexdigest()

    def _compute_state_diff(old_state: dict, new_state: dict) -> dict:
        """Compute which keys changed between old and new state."""
        if old_state is None:
            return new_state

        diff = {}
        all_keys = set(old_state.keys()) | set(new_state.keys())

        for key in all_keys:
            old_val = old_state.get(key)
            new_val = new_state.get(key)

            # Simple comparison - could be more sophisticated
            if old_val != new_val:
                diff[key] = new_val

        return diff

    async def event_generator():
        last_state = None
        last_hash = None

        try:
            # Send initial full state snapshot
            initial_state = await asyncio.to_thread(db.get_module_outputs, workflow_id)
            last_state = initial_state
            last_hash = _compute_state_hash(initial_state)

            yield {
                "event": SSEEventType.STATE_SNAPSHOT.value,
                "data": json.dumps({"state": initial_state})
            }

            # Poll for changes
            while not cancel_event.is_set():
                await asyncio.sleep(poll_interval)

                if cancel_event.is_set():
                    break

                # Check for state changes
                try:
                    current_state = await asyncio.to_thread(db.get_module_outputs, workflow_id)
                    current_hash = _compute_state_hash(current_state)

                    if current_hash != last_hash:
                        # State changed - compute diff and send update
                        diff = _compute_state_diff(last_state, current_state)

                        if diff:
                            yield {
                                "event": SSEEventType.STATE_UPDATE.value,
                                "data": json.dumps({
                                    "changed_keys": list(diff.keys()),
                                    "updates": diff
                                })
                            }

                        last_state = current_state
                        last_hash = current_hash

                except Exception as e:
                    logger.error(f"[STATE STREAM] Error checking state: {e}")

        except asyncio.CancelledError:
            logger.info(f"[STATE STREAM] Client disconnected for workflow {workflow_id[:8]}...")
        except Exception as e:
            logger.error(f"[STATE STREAM] Error: {e}")
            yield {"event": "error", "data": json.dumps({"message": str(e)})}
        finally:
            if stream_key in active_state_streams:
                del active_state_streams[stream_key]

    return EventSourceResponse(
        event_generator(),
        send_timeout=5
    )


@router.get("/{workflow_id}/status", response_model=WorkflowStatusResponse)
async def get_workflow_status(workflow_id: str):
    """Get current status of a workflow"""
    if not db:
        raise HTTPException(status_code=503, detail="Service not initialized")

    workflow = db.get_workflow(workflow_id)
    if not workflow:
        raise HTTPException(status_code=404, detail="Workflow not found")

    position = db.get_workflow_position(workflow_id)
    status = WorkflowStatus(workflow.get("status", "created"))

    # If awaiting input, get the pending interaction request
    interaction_request = None
    if status == WorkflowStatus.AWAITING_INPUT:
        # Get the latest INTERACTION_REQUESTED event
        events = db.get_events(
            workflow_id=workflow_id,
            event_type="interaction_requested",
            limit=1
        )
        if events:
            interaction_data = events[0].get("data", {})
            if interaction_data:
                interaction_request = InteractionRequest(**interaction_data)

    return WorkflowStatusResponse(
        workflow_id=workflow_id,
        project_path=workflow.get("project_path", ""),
        workflow_name=workflow.get("workflow_name", "default"),
        status=status,
        progress=WorkflowProgress(
            current_step=position.get("current_step"),
            completed_steps=position.get("completed_steps", []),
            total_steps=0,  # Would need workflow def to know this
            step_index=len(position.get("completed_steps", []))
        ),
        interaction_request=interaction_request,
        created_at=workflow.get("created_at"),
        updated_at=workflow.get("updated_at")
    )


@router.get("/{workflow_id}/events", response_model=EventsResponse)
async def get_workflow_events(
    workflow_id: str,
    event_type: Optional[str] = Query(None, description="Filter by event type"),
    module_name: Optional[str] = Query(None, description="Filter by module name"),
    limit: Optional[int] = Query(None, description="Limit number of events")
):
    """
    Get events for a workflow.

    Events are returned in chronological order.
    Use filters to narrow down results.
    """
    if not db:
        raise HTTPException(status_code=503, detail="Service not initialized")

    workflow = db.get_workflow(workflow_id)
    if not workflow:
        raise HTTPException(status_code=404, detail="Workflow not found")

    events = db.get_events(
        workflow_id=workflow_id,
        event_type=event_type,
        module_name=module_name,
        limit=limit
    )

    return EventsResponse(
        workflow_id=workflow_id,
        events=[
            EventResponse(
                event_id=e.get("event_id", ""),
                event_type=e.get("event_type", ""),
                timestamp=e.get("timestamp"),
                step_id=e.get("step_id"),
                module_name=e.get("module_name"),
                data=e.get("data", {})
            )
            for e in events
        ],
        total_count=len(events)
    )


@router.delete("/{workflow_id}")
async def delete_workflow(workflow_id: str):
    """Delete a workflow and all its events"""
    if not db:
        raise HTTPException(status_code=503, detail="Service not initialized")

    workflow = db.get_workflow(workflow_id)
    if not workflow:
        raise HTTPException(status_code=404, detail="Workflow not found")

    db.delete_workflow(workflow_id)
    return {"message": "Workflow deleted", "workflow_id": workflow_id}


@router.post("/{workflow_id}/reset")
async def reset_workflow(workflow_id: str):
    """Reset a workflow - clear all events but keep workflow record"""
    if not db:
        raise HTTPException(status_code=503, detail="Service not initialized")

    workflow = db.get_workflow(workflow_id)
    if not workflow:
        raise HTTPException(status_code=404, detail="Workflow not found")

    db.reset_workflow(workflow_id)
    return {"message": "Workflow reset", "workflow_id": workflow_id}


@router.get("/{workflow_id}/tokens")
async def get_workflow_tokens(workflow_id: str):
    """
    Get all token usage records for a workflow.

    Returns array of token usage events with step/module context.
    """
    if not db:
        raise HTTPException(status_code=503, detail="Service not initialized")

    workflow = db.get_workflow(workflow_id)
    if not workflow:
        raise HTTPException(status_code=404, detail="Workflow not found")

    tokens = db.get_token_usage(workflow_id)
    return {"workflow_id": workflow_id, "tokens": tokens}


@router.get("/{workflow_id}/status-display")
async def get_workflow_status_display(workflow_id: str):
    """
    Get status display data for a workflow.

    Returns:
    - Workflow metadata (id, project_path, status, timestamps)
    - Dynamic fields resolved from workflow's status_display config
    - Layout for display arrangement
    """
    if not db:
        raise HTTPException(status_code=503, detail="Service not initialized")

    # Get basic workflow info
    workflow_info = db.get_workflow_status_display(workflow_id)
    if not workflow_info:
        raise HTTPException(status_code=404, detail="Workflow not found")

    # Get workflow config to find status_display settings
    workflow = db.get_workflow(workflow_id)
    workflow_path = workflow.get("workflow_path")

    # Get current state
    module_outputs = db.get_module_outputs(workflow_id)

    # Build display fields from config
    display_fields = []
    layout = []

    if workflow_path:
        try:
            import json
            import os
            from jinja2 import Environment, BaseLoader, UndefinedError

            # Load workflow config
            if os.path.exists(workflow_path):
                with open(workflow_path, 'r', encoding='utf-8') as f:
                    workflow_config = json.load(f)

                status_display_config = workflow_config.get('status_display', {})
                fields_config = status_display_config.get('fields', [])
                layout = status_display_config.get('layout', [])

                # Get current step name
                position = db.get_workflow_position(workflow_id)
                current_step_name = position.get('current_step', '')

                # Create Jinja2 environment
                env = Environment(loader=BaseLoader())

                # Resolve each field
                for field in fields_config:
                    field_id = field.get('id')
                    label = field.get('label', field_id)
                    template_str = field.get('value', '')

                    try:
                        template = env.from_string(template_str)
                        value = template.render(
                            state=module_outputs,
                            current_step_name=current_step_name
                        )
                        # Clean up empty/None values
                        if value and value.strip() and value.strip() != 'None':
                            display_fields.append({
                                'id': field_id,
                                'label': label,
                                'value': value.strip()
                            })
                    except (UndefinedError, Exception):
                        # Skip fields that can't be resolved (missing state)
                        pass
        except Exception as e:
            # Log but continue with basic info
            pass

    return {
        **workflow_info,
        "display_fields": display_fields,
        "layout": layout
    }


# Include router in app
app.include_router(router)


# =============================================================================
# Status Display Endpoints (for status TUI)
# =============================================================================

@app.get("/workflows/active")
async def get_active_workflows():
    """
    Get all active (running) workflows with status data.

    Used by status display app to show running workflows.
    """
    if not db:
        raise HTTPException(status_code=503, detail="Service not initialized")

    workflows = db.get_active_workflows()
    return {"workflows": workflows, "count": len(workflows)}


@app.get("/workflows/all")
async def get_all_workflows(
    limit: int = 50,
    updated_since_hours: Optional[int] = Query(None, description="Filter to workflows updated in last N hours")
):
    """
    Get all workflows with full status data including display fields and tokens.

    Used by status display app to show all workflows (including completed).
    Returns complete data to avoid multiple API calls per workflow.
    """
    if not db:
        raise HTTPException(status_code=503, detail="Service not initialized")

    from jinja2 import Environment, BaseLoader

    # Get workflows with optional time filter
    updated_since = None
    if updated_since_hours:
        updated_since = datetime.utcnow() - timedelta(hours=updated_since_hours)

    workflows = db.get_all_workflows(limit=limit, updated_since=updated_since)

    # Enrich each workflow with display fields and tokens
    enriched = []
    for wf in workflows:
        workflow_id = wf.get("workflow_id")

        # Get tokens
        tokens = db.get_token_usage(workflow_id)

        # Get display fields from workflow config
        display_fields = []
        layout = []
        workflow_path = wf.get("workflow_path")

        if workflow_path:
            try:
                workflow_config_path = workflow_path
                if not workflow_config_path:
                    # Try to get from DB
                    workflow_doc = db.get_workflow(workflow_id)
                    workflow_config_path = workflow_doc.get("workflow_path") if workflow_doc else None

                if workflow_config_path and os.path.exists(workflow_config_path):
                    with open(workflow_config_path, 'r', encoding='utf-8') as f:
                        workflow_config = json.load(f)

                    status_display_config = workflow_config.get('status_display', {})
                    fields_config = status_display_config.get('fields', [])
                    layout = status_display_config.get('layout', [])

                    # Get module outputs for template resolution
                    module_outputs = db.get_module_outputs(workflow_id)
                    current_step_name = wf.get('current_step_name', wf.get('current_step', ''))

                    # Create Jinja2 environment
                    env = Environment(loader=BaseLoader())

                    # Resolve each field
                    for field in fields_config:
                        field_id = field.get('id')
                        label = field.get('label', field_id)
                        template_str = field.get('value', '')

                        try:
                            template = env.from_string(template_str)
                            value = template.render(
                                state=module_outputs,
                                current_step_name=current_step_name
                            )
                            if value and value.strip() and value.strip() != 'None':
                                display_fields.append({
                                    'id': field_id,
                                    'label': label,
                                    'value': value.strip()
                                })
                        except Exception:
                            pass
            except Exception:
                pass

        enriched.append({
            **wf,
            "tokens": tokens,
            "display_fields": display_fields,
            "layout": layout
        })

    return {"workflows": enriched, "count": len(enriched)}


# =============================================================================
# Workflow Files API (for TUI debug mode)
# =============================================================================

@app.get("/workflow/{workflow_id}/files")
async def get_workflow_files(
    workflow_id: str,
    category: Optional[str] = Query(None, description="Filter by category: api_calls, outputs, root"),
    step_id: Optional[str] = Query(None, description="Filter by step_id")
):
    """
    Get all files for a workflow run.

    Used by TUI debug mode to sync files to local filesystem.
    """
    if not db:
        raise HTTPException(status_code=503, detail="Service not initialized")

    # Get files from database
    files = db.get_workflow_files(workflow_id, category=category)

    # Filter by step_id if provided
    if step_id:
        files = [f for f in files if f.get('metadata', {}).get('step_id') == step_id]

    return {"files": files, "count": len(files)}


@app.get("/workflow/{workflow_id}/files/{file_id}")
async def get_workflow_file(workflow_id: str, file_id: str):
    """
    Get a specific file by ID.
    """
    if not db:
        raise HTTPException(status_code=503, detail="Service not initialized")

    file_doc = db.get_workflow_file(file_id)

    if not file_doc:
        raise HTTPException(status_code=404, detail="File not found")

    # Verify file belongs to this workflow
    if file_doc.get('workflow_run_id') != workflow_id:
        raise HTTPException(status_code=404, detail="File not found")

    return file_doc


@app.get("/workflow/{workflow_id}/api-calls")
async def list_api_calls(workflow_id: str):
    """
    List all API calls for a workflow run (grouped by group_id).
    """
    if not db:
        raise HTTPException(status_code=503, detail="Service not initialized")

    api_calls = db.list_api_calls(workflow_id)
    return {"api_calls": api_calls, "count": len(api_calls)}


@app.get("/workflow/{workflow_id}/api-calls/{group_id}")
async def get_api_call_files(workflow_id: str, group_id: str):
    """
    Get all files for a specific API call.
    """
    if not db:
        raise HTTPException(status_code=503, detail="Service not initialized")

    files = db.get_api_call_files(workflow_id, group_id)
    return {"files": list(files.values()), "count": len(files)}


# =============================================================================
# Health Check
# =============================================================================

@app.get("/health")
async def health_check():
    """Health check endpoint"""
    return {
        "status": "healthy",
        "database": "connected" if db else "not connected"
    }


# =============================================================================
# Helper Functions
# =============================================================================

def _summarize_response(response) -> str:
    """Create a brief summary of an interaction response for logging"""
    if response is None:
        return "None"

    # Handle InteractionResponse object
    if hasattr(response, 'selected_values'):
        selected = response.selected_values
        if selected:
            if len(selected) == 1:
                val = selected[0]
                if len(str(val)) > 50:
                    return f"selected: {str(val)[:50]}..."
                return f"selected: {val}"
            return f"selected: [{len(selected)} items]"

    if hasattr(response, 'text_value') and response.text_value:
        text = response.text_value
        if len(text) > 50:
            return f"text: {text[:50]}..."
        return f"text: {text}"

    if hasattr(response, 'custom_value') and response.custom_value:
        return f"custom: {response.custom_value[:50]}..."

    # Fallback
    return str(response)[:100]


def _load_ai_config(config_path: str) -> dict:
    """Load AI configuration from JSON file"""
    if not os.path.exists(config_path):
        return {}

    with open(config_path, 'r', encoding='utf-8') as f:
        config = json.load(f)

    # Read API key from file if specified
    if 'api_key_file' in config:
        api_key_file = config['api_key_file']
        if os.path.exists(api_key_file):
            with open(api_key_file, 'r', encoding='utf-8') as f:
                api_key = f.read().strip()

            provider = config.get('provider', 'openai')
            if provider == 'openai':
                config['openai_api_key'] = api_key
                os.environ['OPENAI_API_KEY'] = api_key
            elif provider == 'anthropic':
                config['anthropic_api_key'] = api_key
                os.environ['ANTHROPIC_API_KEY'] = api_key

    return config


# =============================================================================
# CLI Entry Point
# =============================================================================

def run_server(host: str = "0.0.0.0", port: int = 8000):
    """Run the API server"""
    import uvicorn
    uvicorn.run(app, host=host, port=port)


if __name__ == "__main__":
    run_server()
