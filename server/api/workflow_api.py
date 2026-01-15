"""
Workflow REST API - FastAPI routes for workflow execution.

Endpoints:
- POST /workflow/start - Start or resume a workflow (requires workflow content)
- POST /workflow/{id}/resume - Resume workflow by ID (no content needed)
- POST /workflow/respond - Respond to an interaction
- POST /workflow/retry - Retry a module with feedback
- GET /workflow/{id}/status - Get workflow status
- GET /workflow/{id}/events - Get workflow events
- DELETE /workflow/{id} - Delete a workflow
"""

import os

# Load .env file if it exists (before other imports that might use env vars)
try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass  # python-dotenv not installed, skip
import json
import time
import asyncio
import threading
import logging
import hashlib
import zipfile
import base64
import io
from datetime import datetime, timedelta
from typing import Optional, Dict, Any, Tuple
from fastapi import FastAPI, HTTPException, Query, Header, Depends, Request
from fastapi.middleware.cors import CORSMiddleware
from sse_starlette.sse import EventSourceResponse

from .auth import verify_access_token
from . import auth_routes

# Import workflow resolver for $ref resolution
import sys
_engine_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _engine_dir not in sys.path:
    sys.path.insert(0, _engine_dir)
from engine.workflow_resolver import WorkflowResolver
from .workflow_diff import compute_workflow_diff
from starlette.convertors import Convertor, register_url_convertor


# Custom path convertor that matches anything except reserved words like "confirm"
# This allows deterministic routing without relying on declaration order
class NonReservedPathConvertor(Convertor):
    """Matches any path segment except reserved words (confirm, check, etc.)"""
    regex = r"(?!confirm$|check$)[^/]+"

    def convert(self, value: str) -> str:
        return value

    def to_string(self, value: str) -> str:
        return value


register_url_convertor("non_reserved", NonReservedPathConvertor())

# Configure logger for API
logger = logging.getLogger('workflow.api')

from .models import (
    StartWorkflowRequest,
    StartWorkflowByVersionRequest,
    RespondRequest,
    RetryRequest,
    ResumeWorkflowRequest,
    WorkflowResponse,
    WorkflowStatusResponse,
    EventsResponse,
    EventResponse,
    WorkflowStatus,
    WorkflowProgress,
    SSEEventType,
    SSEEvent,
    InteractionHistoryResponse,
    CompletedInteraction,
)
from .database_provider import DatabaseProvider
from .workflow_processor import WorkflowProcessor
from .utils import sanitize_error_message
from .contract_validation import validate_all_contracts


# =============================================================================
# Contract Validation (fail fast at startup)
# =============================================================================

validate_all_contracts()


# =============================================================================
# App Configuration
# =============================================================================

app = FastAPI(
    title="Workflow API",
    description="REST API for stateless workflow execution with MongoDB event sourcing",
    version="1.0.0"
)

# CORS middleware for web clients
# Note: When using credentials (cookies), we must specify exact origins, not "*"
# Set CORS_ORIGINS env var as comma-separated list, e.g., "http://localhost:5173,http://localhost:3000"
cors_origins_str = os.environ.get("CORS_ORIGINS", "")
CORS_ORIGINS = [origin.strip() for origin in cors_origins_str.split(",") if origin.strip()] if cors_origins_str else ["http://localhost:5173", "http://localhost:3000"]

app.add_middleware(
    CORSMiddleware,
    allow_origins=CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Database and processor - initialized on startup
db: Optional[DatabaseProvider] = None
processor: Optional[WorkflowProcessor] = None

# Active streaming requests - for cancellation support
# Maps workflow_run_id -> threading.Event (set when cancelled)
# Using threading.Event because cancellation signal crosses from async to sync threads
active_streams: Dict[str, threading.Event] = {}

# Active state streams - for state polling cancellation
# Maps stream_key -> {last_state_hash, cancel_event}
active_state_streams: Dict[str, Dict] = {}


@app.on_event("startup")
async def startup():
    """Initialize database connection and processor on startup"""
    global db, processor

    # Get MongoDB connection from environment or use default
    mongo_uri = os.environ.get("MONGODB_URI", "mongodb://localhost:27017")
    db_name = os.environ.get("MONGODB_DATABASE", "workflow_db")

    db = DatabaseProvider(connection_string=mongo_uri, database_name=db_name)
    processor = WorkflowProcessor(db)

    # Set database for auth routes
    auth_routes.set_database(db)


@app.on_event("shutdown")
async def shutdown():
    """Close all active connections and database on shutdown"""
    global db

    # Signal all active SSE streams to close
    logger.info(f"[SHUTDOWN] Closing {len(active_streams)} workflow streams and {len(active_state_streams)} state streams...")

    # Cancel workflow execution streams
    for workflow_run_id, cancel_event in list(active_streams.items()):
        logger.info(f"[SHUTDOWN] Cancelling stream for workflow {workflow_run_id[:8]}...")
        cancel_event.set()

    # Cancel state streams
    for stream_key, stream_info in list(active_state_streams.items()):
        cancel_event = stream_info.get("cancel_event")
        if cancel_event:
            logger.info(f"[SHUTDOWN] Cancelling state stream {stream_key[:16]}...")
            cancel_event.set()

    # Give streams a moment to clean up
    await asyncio.sleep(0.5)

    # Close database connection
    if db:
        db.close()

    logger.info("[SHUTDOWN] Server shutdown complete")


# =============================================================================
# Authentication
# =============================================================================

async def get_current_user_id(
    request: Request,
    x_access_key: Optional[str] = Header(None, alias="X-Access-Key")
) -> str:
    """
    Get user_id from either:
    1. httpOnly cookie (access_token) - for web UI
    2. X-Access-Key header - for CLI/API

    Args:
        request: FastAPI Request object
        x_access_key: Access key from X-Access-Key header

    Returns:
        user_id

    Raises:
        HTTPException: If authentication fails
    """
    if not db:
        raise HTTPException(status_code=503, detail="Service not initialized")

    # Option 1: Check for access token cookie (web UI)
    access_token = request.cookies.get("access_token")
    if access_token:
        try:
            payload = verify_access_token(access_token)
            return payload["user_id"]
        except HTTPException:
            # Token invalid/expired - fall through to check access key
            pass

    # Option 2: Check for X-Access-Key header (CLI/API)
    if x_access_key:
        user = db.user_repo.get_user_by_access_key(x_access_key)
        if user:
            return user["user_id"]

    # Neither method worked
    raise HTTPException(
        status_code=401,
        detail="Unauthorized - provide access_token cookie or X-Access-Key header"
    )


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
    Start a new workflow with uploaded content.

    Accepts workflow content as:
    - dict: Pre-resolved workflow JSON (all $refs already expanded)
    - str: Base64-encoded zip file containing workflow folder

    For zip content, workflow_entry_point specifies the main workflow file.

    If a different version already exists for this template, returns requires_confirmation
    with a diff. Use /start/confirm to proceed with the new version.

    For starting with an existing stored version, use POST /start/{version_id} instead.
    """
    start_time = time.time()
    logger.info(f"[API REQUEST] POST /workflow/start - project={request.project_name}, force_new={request.force_new}, user_id={user_id}, capabilities={request.capabilities}")

    if not processor:
        raise HTTPException(status_code=503, detail="Service not initialized")
    if not db:
        raise HTTPException(status_code=503, detail="Database not initialized")

    # 1. Resolve workflow content (zip or JSON)
    try:
        resolved_workflow, content_hash, source_type = _resolve_workflow_from_content(
            request.workflow_content,
            request.workflow_entry_point
        )
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except FileNotFoundError as e:
        raise HTTPException(status_code=400, detail=str(e))

    # 2. Extract workflow_template_name from resolved workflow
    workflow_template_name = resolved_workflow.get('workflow_id')
    if not workflow_template_name:
        raise HTTPException(
            status_code=400,
            detail="Workflow JSON missing 'workflow_id' field"
        )

    logger.debug(f"[WORKFLOW] Resolved workflow: template={workflow_template_name}, hash={content_hash[:20]}..., source={source_type}")

    # 3. Check for existing source version (raw or unresolved) with different hash
    existing_version = db.get_latest_source_version(workflow_template_name, user_id)
    if existing_version:
        if existing_version.get("content_hash") == content_hash:
            # Same version exists - use it (no diff needed)
            version_id = existing_version.get("workflow_version_id")
            logger.debug(f"[WORKFLOW] Found existing version with same hash: {version_id}")
        else:
            # Different version exists - compute diff and return for confirmation
            old_workflow = existing_version.get("resolved_workflow", {})
            diff = compute_workflow_diff(old_workflow, resolved_workflow)

            logger.debug(f"[WORKFLOW] Version change detected: {diff['summary']}")

            return WorkflowResponse(
                workflow_run_id="",  # No workflow created yet
                status=WorkflowStatus.CREATED,
                message="Workflow version changed - confirmation required",
                result={
                    "requires_confirmation": True,
                    "version_diff": diff,
                    "old_hash": existing_version.get("content_hash"),
                    "new_hash": content_hash
                }
            )
    else:
        # No existing version - create source version and resolve execution groups
        version_id, template_id, is_new = db.process_and_store_workflow_versions(
            resolved_workflow=resolved_workflow,
            content_hash=content_hash,
            source_type=source_type,
            workflow_template_name=workflow_template_name,
            user_id=user_id
        )
        logger.debug(f"[WORKFLOW] Created new version: {version_id}")

    # 4. Set API keys in environment
    ai_config = request.ai_config or {}
    if 'api_key' in ai_config:
        provider = ai_config.get('provider', 'openai')
        if provider == 'openai':
            ai_config['openai_api_key'] = ai_config['api_key']
            os.environ['OPENAI_API_KEY'] = ai_config['api_key']
        elif provider == 'anthropic':
            ai_config['anthropic_api_key'] = ai_config['api_key']
            os.environ['ANTHROPIC_API_KEY'] = ai_config['api_key']
    if 'openai_api_key' in ai_config:
        os.environ['OPENAI_API_KEY'] = ai_config['openai_api_key']
    if 'anthropic_api_key' in ai_config:
        os.environ['ANTHROPIC_API_KEY'] = ai_config['anthropic_api_key']

    # 5. Call processor with version_id
    result = await asyncio.to_thread(
        processor.start_workflow,
        version_id=version_id,
        project_name=request.project_name,
        workflow_template_name=workflow_template_name,
        user_id=user_id,
        ai_config=ai_config,
        force_new=request.force_new,
        capabilities=request.capabilities
    )

    elapsed_ms = (time.time() - start_time) * 1000
    logger.info(f"[API RESPONSE] POST /workflow/start - status={result.status}, workflow_run_id={result.workflow_run_id}, elapsed={elapsed_ms:.0f}ms")

    return result


@router.post("/start/confirm", response_model=WorkflowResponse)
async def confirm_workflow_start(
    request: StartWorkflowRequest,
    user_id: str = Depends(get_current_user_id)
):
    """
    Confirm and start a workflow after version change was detected.

    This is called after /start returns requires_confirmation=True.
    The workflow will be started with the new version (user confirmed the diff).
    """
    start_time = time.time()
    logger.info(f"[API REQUEST] POST /workflow/start/confirm - project={request.project_name}, force_new={request.force_new}, user_id={user_id}")

    if not processor:
        raise HTTPException(status_code=503, detail="Service not initialized")
    if not db:
        raise HTTPException(status_code=503, detail="Database not initialized")

    # 1. Resolve workflow content
    try:
        resolved_workflow, content_hash, source_type = _resolve_workflow_from_content(
            request.workflow_content,
            request.workflow_entry_point
        )
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))

    workflow_template_name = resolved_workflow.get('workflow_id')
    if not workflow_template_name:
        raise HTTPException(status_code=400, detail="Workflow JSON missing 'workflow_id' field")

    # 2. Create source version and resolve execution groups (user confirmed they want this new version)
    version_id, template_id, is_new = db.process_and_store_workflow_versions(
        resolved_workflow=resolved_workflow,
        content_hash=content_hash,
        source_type=source_type,
        workflow_template_name=workflow_template_name,
        user_id=user_id
    )
    logger.debug(f"[WORKFLOW] Confirmed version: {version_id}, is_new={is_new}")

    # 3. Set API keys in environment
    ai_config = request.ai_config or {}
    if 'api_key' in ai_config:
        provider = ai_config.get('provider', 'openai')
        if provider == 'openai':
            ai_config['openai_api_key'] = ai_config['api_key']
            os.environ['OPENAI_API_KEY'] = ai_config['api_key']
        elif provider == 'anthropic':
            ai_config['anthropic_api_key'] = ai_config['api_key']
            os.environ['ANTHROPIC_API_KEY'] = ai_config['api_key']
    if 'openai_api_key' in ai_config:
        os.environ['OPENAI_API_KEY'] = ai_config['openai_api_key']
    if 'anthropic_api_key' in ai_config:
        os.environ['ANTHROPIC_API_KEY'] = ai_config['anthropic_api_key']

    # 4. Call processor with version_id
    result = await asyncio.to_thread(
        processor.start_workflow,
        version_id=version_id,
        project_name=request.project_name,
        workflow_template_name=workflow_template_name,
        user_id=user_id,
        ai_config=ai_config,
        force_new=request.force_new,
        capabilities=request.capabilities
    )

    elapsed_ms = (time.time() - start_time) * 1000
    logger.info(f"[API RESPONSE] POST /workflow/start/confirm - status={result.status}, workflow_run_id={result.workflow_run_id}, elapsed={elapsed_ms:.0f}ms")

    return result


@router.post("/start/{workflow_version_id:non_reserved}", response_model=WorkflowResponse)
async def start_workflow_by_version(
    workflow_version_id: str,
    request: StartWorkflowByVersionRequest,
    user_id: str = Depends(get_current_user_id)
):
    """
    Start a workflow with an existing version.

    This endpoint is used when starting from a stored version (e.g., from template selection).
    The version_id should be a source version (raw or unresolved), not a resolved version.

    The processor will:
    1. If version has execution groups (unresolved), select best resolved version based on capabilities
    2. If version is raw (no execution groups), use directly
    3. Create or resume workflow run
    4. Execute

    Use POST /start (with content) for uploading new workflow content.
    """
    start_time = time.time()
    logger.info(f"[API REQUEST] POST /workflow/start/{workflow_version_id} - project={request.project_name}, user_id={user_id}")

    if not processor:
        raise HTTPException(status_code=503, detail="Service not initialized")
    if not db:
        raise HTTPException(status_code=503, detail="Database not initialized")

    # 1. Validate version exists
    version = db.get_workflow_version_by_id(workflow_version_id)
    if not version:
        raise HTTPException(status_code=404, detail=f"Workflow version not found: {workflow_version_id}")

    # 2. Validate version_type is source (raw or unresolved), not resolved
    version_type = version.get("version_type")
    if version_type == "resolved":
        raise HTTPException(
            status_code=400,
            detail="Cannot start with a resolved version. Use the source version (raw or unresolved) from /workflow-templates."
        )

    # 3. Get workflow_template_name
    template = db.workflow_templates.find_one(
        {"workflow_template_id": version.get("workflow_template_id")},
        {"workflow_template_name": 1}
    )
    if not template:
        raise HTTPException(status_code=500, detail="Could not find template for this version")

    workflow_template_name = template.get("workflow_template_name")

    # 4. Validate version has content (processor will get content via get_version_for_capabilities)
    if not version.get("resolved_workflow"):
        raise HTTPException(status_code=500, detail="Version is missing resolved_workflow content")

    # 5. Set API keys in environment
    ai_config = request.ai_config or {}
    if 'api_key' in ai_config:
        provider = ai_config.get('provider', 'openai')
        if provider == 'openai':
            ai_config['openai_api_key'] = ai_config['api_key']
            os.environ['OPENAI_API_KEY'] = ai_config['api_key']
        elif provider == 'anthropic':
            ai_config['anthropic_api_key'] = ai_config['api_key']
            os.environ['ANTHROPIC_API_KEY'] = ai_config['api_key']
    if 'openai_api_key' in ai_config:
        os.environ['OPENAI_API_KEY'] = ai_config['openai_api_key']
    if 'anthropic_api_key' in ai_config:
        os.environ['ANTHROPIC_API_KEY'] = ai_config['anthropic_api_key']

    # 6. Call processor with version_id
    # Processor handles version selection (if unresolved, selects best resolved)
    result = await asyncio.to_thread(
        processor.start_workflow,
        version_id=workflow_version_id,
        project_name=request.project_name,
        workflow_template_name=workflow_template_name,
        user_id=user_id,
        ai_config=ai_config,
        force_new=request.force_new,
        capabilities=request.capabilities
    )

    elapsed_ms = (time.time() - start_time) * 1000
    logger.info(f"[API RESPONSE] POST /workflow/start/{workflow_version_id} - status={result.status}, "
               f"workflow_run_id={result.workflow_run_id}, elapsed={elapsed_ms:.0f}ms")

    return result


@router.get("/check")
async def check_existing_workflow(
    project_name: str = Query(..., description="Project name to check"),
    workflow_template_name: str = Query(..., description="Workflow template name (workflow_run_id from JSON)"),
    user_id: str = Depends(get_current_user_id)
):
    """
    Check if an active workflow exists for user, project, and template.

    Unique key: user_id + workflow_template_name + project_name

    Returns:
    - exists: True if an active workflow exists
    - workflow_run_id: ID of the existing workflow (if exists)
    - status: Current status of the workflow (if exists)
    - current_step: Current step name (if exists)
    - current_module: Current module name (if exists)
    """
    if not db:
        raise HTTPException(status_code=503, detail="Service not initialized")

    workflow = db.workflow_repo.get_workflow_by_project(user_id, project_name, workflow_template_name)
    if workflow:
        return {
            "exists": True,
            "workflow_run_id": workflow.get("workflow_run_id"),
            "status": workflow.get("status"),
            "current_step": workflow.get("current_step"),
            "current_module": workflow.get("current_module"),
            "created_at": workflow.get("created_at"),
            "updated_at": workflow.get("updated_at")
        }
    return {"exists": False}


@router.post("/respond")  # Removed response_model to skip Pydantic validation
async def respond_to_interaction(
    request: RespondRequest,
    user_id: str = Depends(get_current_user_id)
):
    """
    Respond to a pending interaction.

    The interaction_id must match the pending interaction's ID.

    Returns the next workflow state (may be another interaction or completion).
    """
    start_time = time.time()

    # Log request - summarize response content
    response_summary = _summarize_response(request.response)
    logger.info(f"[API REQUEST] POST /workflow/respond - workflow={request.workflow_run_id[:8]}..., interaction={request.interaction_id}, response={response_summary}")

    if not processor:
        raise HTTPException(status_code=503, detail="Service not initialized")

    result = await asyncio.to_thread(
        processor.respond,
        workflow_run_id=request.workflow_run_id,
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
async def retry_module(
    request: RetryRequest,
    user_id: str = Depends(get_current_user_id)
):
    """
    Retry a specific module with optional feedback.

    The target_module should be the module name (from 'name' field in workflow config).
    Feedback will be included in the API call to guide regeneration.
    """
    start_time = time.time()
    feedback_summary = request.feedback[:50] + "..." if request.feedback and len(request.feedback) > 50 else request.feedback
    logger.info(f"[API REQUEST] POST /workflow/retry - workflow={request.workflow_run_id[:8]}..., target={request.target_module}, feedback={feedback_summary}")

    if not processor:
        raise HTTPException(status_code=503, detail="Service not initialized")

    result = await asyncio.to_thread(
        processor.retry,
        workflow_run_id=request.workflow_run_id,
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

@router.get("/{workflow_run_id}/stream")
async def stream_workflow(
    workflow_run_id: str,
    user_id: str = Depends(get_current_user_id)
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
    if not processor:
        raise HTTPException(status_code=503, detail="Service not initialized")

    workflow = db.workflow_repo.get_workflow(workflow_run_id)
    if not workflow:
        raise HTTPException(status_code=404, detail="Workflow not found")

    logger.info(f"[SSE] Client connected for workflow {workflow_run_id[:8]}...")

    # Create cancellation event for this stream
    # Using threading.Event because it needs to be visible across async/sync boundary
    cancel_event = threading.Event()
    active_streams[workflow_run_id] = cancel_event

    async def event_generator():
        try:
            # Get events from processor's streaming execution
            async for event in processor.execute_stream(workflow_run_id, cancel_event):
                if cancel_event.is_set():
                    yield {"event": "cancelled", "data": json.dumps({})}
                    break
                yield {"event": event.type.value, "data": json.dumps(event.data)}
        except asyncio.CancelledError:
            # Client disconnected
            logger.info(f"[SSE] Client disconnected for workflow {workflow_run_id[:8]}...")
            cancel_event.set()  # Signal cancellation to processor
        except Exception as e:
            logger.error(f"[SSE] Error in stream for workflow {workflow_run_id[:8]}: {e}")
            yield {"event": "error", "data": json.dumps({"message": sanitize_error_message(str(e))})}
        finally:
            # Cleanup
            if workflow_run_id in active_streams:
                del active_streams[workflow_run_id]

    return EventSourceResponse(
        event_generator(),
        send_timeout=5  # Timeout for sending events - helps detect hung connections
    )


@router.post("/{workflow_run_id}/stream/respond")
async def stream_respond(
    workflow_run_id: str,
    request: RespondRequest,
    user_id: str = Depends(get_current_user_id)
):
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

    workflow = db.workflow_repo.get_workflow(workflow_run_id)
    t_after_db = time.time()
    logger.info(f"[SSE TIMING] db.get_workflow: {(t_after_db - t_after_processor_check)*1000:.0f}ms")

    if not workflow:
        raise HTTPException(status_code=404, detail="Workflow not found")

    logger.info(f"[SSE] Stream respond for workflow {workflow_run_id[:8]}..., interaction={request.interaction_id}")
    logger.info(f"[SSE] Response data: value={request.response.value}, selected_indices={request.response.selected_indices}, form_data={request.response.form_data}")

    # Create cancellation event for this stream
    # Using threading.Event because it needs to be visible across async/sync boundary
    cancel_event = threading.Event()
    active_streams[workflow_run_id] = cancel_event

    async def event_generator():
        try:
            # Process the response and stream execution
            async for event in processor.respond_stream(
                workflow_run_id=workflow_run_id,
                interaction_id=request.interaction_id,
                response=request.response,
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
        send_timeout=5  # Timeout for sending events - helps detect hung connections
    )


@router.post("/{workflow_run_id}/cancel")
async def cancel_workflow(
    workflow_run_id: str,
    user_id: str = Depends(get_current_user_id)
):
    """
    Cancel an active workflow execution.

    If the workflow has an active streaming connection, this will
    signal cancellation to abort any in-progress API calls.
    """
    if workflow_run_id in active_streams:
        active_streams[workflow_run_id].set()
        logger.info(f"[SSE] Cancellation requested for workflow {workflow_run_id[:8]}...")
        return {"message": "Cancellation requested", "workflow_run_id": workflow_run_id}
    else:
        return {"message": "No active stream found", "workflow_run_id": workflow_run_id}


# =============================================================================
# State Streaming Endpoints
# =============================================================================

@router.get("/{workflow_run_id}/state")
async def get_workflow_state(
    workflow_run_id: str,
    user_id: str = Depends(get_current_user_id)
):
    """
    Get current workflow state (all module outputs and state-mapped values).

    Returns the complete state as a dictionary.
    """
    if not db:
        raise HTTPException(status_code=503, detail="Service not initialized")

    workflow = db.workflow_repo.get_workflow(workflow_run_id)
    if not workflow:
        raise HTTPException(status_code=404, detail="Workflow not found")

    # Get all module outputs (includes state-mapped values)
    state = db.get_module_outputs(workflow_run_id)

    return {
        "workflow_run_id": workflow_run_id,
        "state": state
    }


@router.get("/{workflow_run_id}/state/v2")
async def get_workflow_state_v2(
    workflow_run_id: str,
    user_id: str = Depends(get_current_user_id)
):
    """
    Get current workflow state in hierarchical format.

    Returns state organized by step -> module -> outputs.

    Response format:
    {
        "workflow_run_id": "...",
        "state": {
            "steps": {
                "step_id": {
                    "modules": {
                        "module_name": { ...module outputs... }
                    }
                }
            },
            "state_mapped": {
                "key": value  # Flat state-mapped values
            }
        }
    }
    """
    if not db:
        raise HTTPException(status_code=503, detail="Service not initialized")

    workflow = db.workflow_repo.get_workflow(workflow_run_id)
    if not workflow:
        raise HTTPException(status_code=404, detail="Workflow not found")

    # Get hierarchical state
    state = db.get_module_outputs_hierarchical(workflow_run_id)

    return {
        "workflow_run_id": workflow_run_id,
        "state": state
    }


@router.get("/{workflow_run_id}/state/v2/stream")
async def stream_workflow_state_v2(
    workflow_run_id: str,
    poll_interval: float = Query(1.0, description="Polling interval in seconds"),
    user_id: str = Depends(get_current_user_id)
):
    """
    Stream workflow state updates via SSE in hierarchical format.

    Same as /state/stream but returns hierarchical structure:
    {
        "steps": { step_id: { "modules": { module_name: data } } },
        "state_mapped": { key: value }
    }
    """
    if not db:
        raise HTTPException(status_code=503, detail="Service not initialized")

    workflow = db.workflow_repo.get_workflow(workflow_run_id)
    if not workflow:
        raise HTTPException(status_code=404, detail="Workflow not found")

    logger.info(f"[STATE STREAM V2] Client connected for workflow {workflow_run_id[:8]}...")

    cancel_event = threading.Event()
    stream_key = f"state_v2_{workflow_run_id}"
    active_state_streams[stream_key] = {
        "last_state_hash": None,
        "cancel_event": cancel_event
    }

    def _compute_state_hash(state: dict) -> str:
        import hashlib
        state_str = json.dumps(state, sort_keys=True, default=str)
        return hashlib.md5(state_str.encode()).hexdigest()

    async def event_generator():
        last_hash = None

        try:
            # Send initial full state snapshot (hierarchical)
            initial_state = await asyncio.to_thread(db.get_module_outputs_hierarchical, workflow_run_id)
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

                try:
                    current_state = await asyncio.to_thread(db.get_module_outputs_hierarchical, workflow_run_id)
                    current_hash = _compute_state_hash(current_state)

                    if current_hash != last_hash:
                        # State changed - send full snapshot (simpler than computing hierarchical diff)
                        yield {
                            "event": SSEEventType.STATE_SNAPSHOT.value,
                            "data": json.dumps({"state": current_state})
                        }
                        last_hash = current_hash

                except Exception as e:
                    logger.error(f"[STATE STREAM V2] Error polling state: {e}")
                    yield {
                        "event": "error",
                        "data": json.dumps({"message": "Error polling state"})
                    }
                    break

        except asyncio.CancelledError:
            logger.info(f"[STATE STREAM V2] Client disconnected for workflow {workflow_run_id[:8]}...")
        finally:
            if stream_key in active_state_streams:
                del active_state_streams[stream_key]

    return EventSourceResponse(
        event_generator(),
        send_timeout=5
    )


@router.get("/{workflow_run_id}/definition")
async def get_workflow_definition(
    workflow_run_id: str,
    user_id: str = Depends(get_current_user_id)
):
    """
    Get the resolved workflow definition for a workflow run.

    Returns the full workflow definition including all steps and module configurations.
    If the current version is resolved, also includes the source (parent) definition.
    """
    if not db:
        raise HTTPException(status_code=503, detail="Service not initialized")

    workflow = db.workflow_repo.get_workflow(workflow_run_id)
    if not workflow:
        raise HTTPException(status_code=404, detail="Workflow not found")

    version_id = workflow.get("current_workflow_version_id")
    if not version_id:
        raise HTTPException(status_code=404, detail="Workflow version not found")

    # Get version with parent (if resolved)
    result = db.get_version_with_parent(version_id)
    if not result:
        raise HTTPException(status_code=404, detail="Workflow version not found")

    resolved_workflow = result.get("resolved_workflow")
    if not resolved_workflow:
        raise HTTPException(status_code=404, detail="Resolved workflow not found")

    response = {
        "workflow_run_id": workflow_run_id,
        "version_id": version_id,
        "definition": resolved_workflow,
    }

    # Include source definition if this is a resolved version
    parent_version = result.get("parent_version")
    if parent_version:
        response["raw_definition"] = parent_version.get("resolved_workflow")

    return response


@router.get("/{workflow_run_id}/state/stream")
async def stream_workflow_state(
    workflow_run_id: str,
    poll_interval: float = Query(1.0, description="Polling interval in seconds"),
    user_id: str = Depends(get_current_user_id)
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

    workflow = db.workflow_repo.get_workflow(workflow_run_id)
    if not workflow:
        raise HTTPException(status_code=404, detail="Workflow not found")

    logger.info(f"[STATE STREAM] Client connected for workflow {workflow_run_id[:8]}...")

    # Create tracking for this stream
    cancel_event = threading.Event()
    stream_key = f"state_{workflow_run_id}"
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
            initial_state = await asyncio.to_thread(db.get_module_outputs, workflow_run_id)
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
                    current_state = await asyncio.to_thread(db.get_module_outputs, workflow_run_id)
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
            logger.info(f"[STATE STREAM] Client disconnected for workflow {workflow_run_id[:8]}...")
        except Exception as e:
            logger.error(f"[STATE STREAM] Error: {e}")
            yield {"event": "error", "data": json.dumps({"message": sanitize_error_message(str(e))})}
        finally:
            if stream_key in active_state_streams:
                del active_state_streams[stream_key]

    return EventSourceResponse(
        event_generator(),
        send_timeout=5
    )


@router.get("/{workflow_run_id}/status", response_model=WorkflowStatusResponse)
async def get_workflow_status(
    workflow_run_id: str,
    user_id: str = Depends(get_current_user_id)
):
    """Get current status of a workflow"""
    if not db:
        raise HTTPException(status_code=503, detail="Service not initialized")

    workflow = db.workflow_repo.get_workflow(workflow_run_id)
    if not workflow:
        raise HTTPException(status_code=404, detail="Workflow not found")

    position = db.get_workflow_position(workflow_run_id)
    status = WorkflowStatus(workflow.get("status", "created"))

    # If awaiting input, get the pending interaction request
    interaction_request = None
    if status == WorkflowStatus.AWAITING_INPUT:
        # Get the latest INTERACTION_REQUESTED event
        events = db.get_events(
            workflow_run_id=workflow_run_id,
            event_type="interaction_requested",
            limit=1
        )
        if events:
            interaction_data = events[0].get("data", {})
            if interaction_data:
                # Pass dict directly - Pydantic auto-coerces to ApiInteractionRequest
                interaction_request = interaction_data

    return WorkflowStatusResponse(
        workflow_run_id=workflow_run_id,
        project_name=workflow.get("project_name", ""),
        workflow_template_name=workflow.get("workflow_template_name", "default"),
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


@router.post("/{workflow_run_id}/resume", response_model=WorkflowResponse)
async def resume_workflow(
    workflow_run_id: str,
    request: Optional[ResumeWorkflowRequest] = None,
    user_id: str = Depends(get_current_user_id)
):
    """
    Resume an existing workflow by ID.

    Supports two modes:
    1. Simple resume: No workflow_content, loads stored definition
    2. Resume with update: Provide workflow_content to update before resuming
       - If version changed, returns requires_confirmation with version diff
       - Use /resume/confirm endpoint to confirm the update

    Returns:
    - If awaiting_input: Returns pending interaction
    - If processing: Returns processing status (client should connect to SSE)
    - If completed: Returns completed status
    - If error: Returns error status with message
    - If version changed: Returns requires_confirmation with diff
    """
    if not db:
        raise HTTPException(status_code=503, detail="Service not initialized")

    try:
        # 1. Check workflow exists and user owns it (fail fast)
        user_owns, workflow_exists = db.workflow_repo.workflow_run_exists(user_id, workflow_run_id)
        if not workflow_exists:
            raise HTTPException(status_code=404, detail="Workflow not found")
        if not user_owns:
            raise HTTPException(status_code=403, detail="Access denied")

        # 2. Check for and apply recovery if workflow is in inconsistent state
        recovery = db.recover_workflow(workflow_run_id)
        if recovery:
            logger.info(f"[RESUME] Applied recovery: {recovery['reason']}")

        # 3. Get workflow (after potential recovery)
        workflow = db.workflow_repo.get_workflow(workflow_run_id)

        # 4. Get current workflow version
        current_version_id = workflow.get("current_workflow_version_id")
        if not current_version_id:
            logger.error(f"[RESUME] No current_workflow_version_id for workflow {workflow_run_id}")
            raise HTTPException(status_code=500, detail="Workflow version not found - no version ID")

        current_version = db.get_workflow_version_by_id(current_version_id)
        if not current_version:
            logger.error(f"[RESUME] Version not found for version_id {current_version_id}")
            raise HTTPException(status_code=500, detail="Workflow version not found")

        stored_workflow = current_version.get("resolved_workflow", {})

        # 5. Handle "resume with update" - check if new content provided
        if request and request.workflow_content:
            logger.debug(f"[RESUME] Resume with update requested for workflow {workflow_run_id}")
            try:
                new_workflow, new_hash, source_type = _resolve_workflow_from_content(
                    request.workflow_content,
                    request.workflow_entry_point
                )
            except ValueError as e:
                raise HTTPException(status_code=400, detail=str(e))

            # Get SOURCE version for comparison
            # If current version is resolved, compare against its parent (unresolved)
            # If current version is raw, compare directly
            current_version_type = current_version.get("version_type")
            if current_version_type == "resolved":
                # Get parent (unresolved) version for comparison
                parent_id = current_version.get("parent_workflow_version_id")
                source_version = db.get_workflow_version_by_id(parent_id) if parent_id else current_version
            else:
                # raw or unresolved - use directly
                source_version = current_version

            source_hash = source_version.get("content_hash", "") if source_version else ""
            source_workflow = source_version.get("resolved_workflow", {}) if source_version else {}

            # Compare new content against source version
            if new_hash != source_hash:
                diff = compute_workflow_diff(source_workflow, new_workflow)
                logger.debug(f"[RESUME] Version change detected: {diff['summary']}")

                return WorkflowResponse(
                    workflow_run_id=workflow_run_id,
                    status=WorkflowStatus.CREATED,
                    message="Workflow version changed - confirmation required",
                    result={
                        "requires_confirmation": True,
                        "version_diff": diff,
                        "old_hash": source_hash,
                        "new_hash": new_hash
                    }
                )

            # Same version, no confirmation needed - continue with resume
            logger.debug(f"[RESUME] No version change, continuing with resume")

        # current_workflow_version_id points to the version being executed (raw or resolved)
        steps = stored_workflow.get("steps", [])

        # 6. Get current position
        position = db.get_workflow_position(workflow_run_id)
        current_status = WorkflowStatus(workflow.get("status", "created"))

        # Build progress info
        progress = WorkflowProgress(
            current_step=position.get("current_step"),
            completed_steps=position.get("completed_steps", []),
            total_steps=len(steps),
            step_index=len(position.get("completed_steps", []))
        )

        # 7. Check for pending interaction
        pending_interaction = position.get("pending_interaction")
        logger.debug(f"[RESUME] workflow={workflow_run_id}, status={current_status}, has_pending={pending_interaction is not None}")
        if pending_interaction:
            logger.debug(f"[RESUME] Returning pending interaction type={pending_interaction.get('interaction_type')}")
            return WorkflowResponse(
                workflow_run_id=workflow_run_id,
                status=WorkflowStatus.AWAITING_INPUT,
                message="Pending interaction",
                interaction_request=pending_interaction,
                progress=progress
            )

        # 8. Handle completed/error states
        if current_status == WorkflowStatus.COMPLETED:
            return WorkflowResponse(
                workflow_run_id=workflow_run_id,
                status=WorkflowStatus.COMPLETED,
                message="Workflow completed",
                progress=progress
            )

        if current_status == WorkflowStatus.ERROR:
            return WorkflowResponse(
                workflow_run_id=workflow_run_id,
                status=WorkflowStatus.ERROR,
                message="Workflow in error state",
                error=workflow.get("error_message"),
                progress=progress
            )

        # 9. For processing or created status, client should connect to SSE
        return WorkflowResponse(
            workflow_run_id=workflow_run_id,
            status=current_status,
            message="Workflow is processing" if current_status == WorkflowStatus.PROCESSING else "Workflow ready",
            progress=progress
        )

    except HTTPException:
        raise
    except Exception as e:
        logger.exception(f"[RESUME] Unexpected error resuming workflow {workflow_run_id}")
        raise HTTPException(status_code=500, detail=f"Failed to resume workflow: {str(e)}")


@router.post("/{workflow_run_id}/resume/confirm", response_model=WorkflowResponse)
async def confirm_resume_with_update(
    workflow_run_id: str,
    request: ResumeWorkflowRequest,
    user_id: str = Depends(get_current_user_id)
):
    """
    Confirm resume with updated workflow after version change was detected.

    Called after /resume returns requires_confirmation=True.
    Creates new version and resumes execution with it.
    """
    if not db or not processor:
        raise HTTPException(status_code=503, detail="Service not initialized")

    try:
        # 1. Get workflow from database
        workflow = db.workflow_repo.get_workflow(workflow_run_id)
        if not workflow:
            raise HTTPException(status_code=404, detail="Workflow not found")

        # 2. Verify user owns this workflow
        if workflow.get("user_id") != user_id:
            raise HTTPException(status_code=403, detail="Access denied")

        # 3. Resolve new workflow content
        if not request.workflow_content:
            raise HTTPException(status_code=400, detail="workflow_content is required for confirm")

        try:
            new_workflow, new_hash, source_type = _resolve_workflow_from_content(
                request.workflow_content,
                request.workflow_entry_point
            )
        except ValueError as e:
            raise HTTPException(status_code=400, detail=str(e))

        workflow_template_name = new_workflow.get("workflow_id")
        if not workflow_template_name:
            raise HTTPException(status_code=400, detail="Workflow JSON missing 'workflow_id' field")

        # 4. Create source version and resolve execution groups (user confirmed they want this new version)
        version_id, template_id, is_new = db.process_and_store_workflow_versions(
            resolved_workflow=new_workflow,
            content_hash=new_hash,
            source_type=source_type,
            workflow_template_name=workflow_template_name,
            user_id=user_id
        )
        logger.debug(f"[RESUME CONFIRM] Created/got version: {version_id}, is_new={is_new}")

        # 5. Set API keys in environment
        ai_config = request.ai_config or {}
        if 'openai_api_key' in ai_config:
            os.environ['OPENAI_API_KEY'] = ai_config['openai_api_key']
        if 'anthropic_api_key' in ai_config:
            os.environ['ANTHROPIC_API_KEY'] = ai_config['anthropic_api_key']

        # 6. Call processor with version_id
        result = await asyncio.to_thread(
            processor.resume_workflow_with_update,
            workflow_run_id=workflow_run_id,
            version_id=version_id,
            user_id=user_id,
            ai_config=ai_config,
            capabilities=request.capabilities
        )

        logger.debug(f"[RESUME CONFIRM] Updated workflow {workflow_run_id} with new version {version_id}")
        return result

    except HTTPException:
        raise
    except Exception as e:
        logger.exception(f"[RESUME CONFIRM] Unexpected error confirming resume for {workflow_run_id}")
        raise HTTPException(status_code=500, detail=f"Failed to confirm resume: {str(e)}")


@router.get("/{workflow_run_id}/events", response_model=EventsResponse)
async def get_workflow_events(
    workflow_run_id: str,
    event_type: Optional[str] = Query(None, description="Filter by event type"),
    module_name: Optional[str] = Query(None, description="Filter by module name"),
    limit: Optional[int] = Query(None, description="Limit number of events"),
    user_id: str = Depends(get_current_user_id)
):
    """
    Get events for a workflow.

    Events are returned in chronological order.
    Use filters to narrow down results.
    """
    if not db:
        raise HTTPException(status_code=503, detail="Service not initialized")

    workflow = db.workflow_repo.get_workflow(workflow_run_id)
    if not workflow:
        raise HTTPException(status_code=404, detail="Workflow not found")

    events = db.get_events(
        workflow_run_id=workflow_run_id,
        event_type=event_type,
        module_name=module_name,
        limit=limit
    )

    return EventsResponse(
        workflow_run_id=workflow_run_id,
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


@router.get("/{workflow_run_id}/interaction-history", response_model=InteractionHistoryResponse)
async def get_interaction_history(
    workflow_run_id: str,
    user_id: str = Depends(get_current_user_id)
):
    """
    Get interaction history for a workflow.

    Returns all completed interactions (request + response pairs) in chronological order.
    Also includes the current pending interaction if one exists.

    Used by WebUI to display scrollable interaction history.
    """
    if not db:
        raise HTTPException(status_code=503, detail="Service not initialized")

    # Verify workflow exists and user has access
    user_owns, exists = db.workflow_repo.workflow_run_exists(user_id, workflow_run_id)
    if not exists:
        raise HTTPException(status_code=404, detail="Workflow not found")
    if not user_owns:
        raise HTTPException(status_code=403, detail="Access denied")

    # Get completed interactions
    interactions = db.get_interaction_history(workflow_run_id)

    # Get current workflow position to check for pending interaction
    position = db.get_workflow_position(workflow_run_id)
    pending_data = position.get("pending_interaction")

    # Convert pending interaction to ApiInteractionRequest if exists
    pending_interaction = None
    if pending_data:
        from .models import ApiInteractionRequest, ApiInteractionType
        try:
            pending_interaction = ApiInteractionRequest(
                interaction_id=pending_data.get("interaction_id", ""),
                interaction_type=ApiInteractionType(pending_data.get("interaction_type", "text_input")),
                title=pending_data.get("title", ""),
                prompt=pending_data.get("prompt", ""),
                description=pending_data.get("description", ""),
                options=pending_data.get("options", []),
                min_selections=pending_data.get("min_selections", 1),
                max_selections=pending_data.get("max_selections", 1),
                groups=pending_data.get("groups", {}),
                display_data=pending_data.get("display_data", {}),
                multiline=pending_data.get("multiline", False),
                placeholder=pending_data.get("placeholder", ""),
                default_value=pending_data.get("default_value", ""),
                context=pending_data.get("context", {}),
            )
        except Exception:
            # If conversion fails, just don't include pending
            pass

    return InteractionHistoryResponse(
        workflow_run_id=workflow_run_id,
        interactions=[
            CompletedInteraction(
                interaction_id=i.get("interaction_id", ""),
                request=i.get("request", {}),
                response=i.get("response", {}),
                timestamp=i.get("timestamp"),
                step_id=i.get("step_id"),
                module_name=i.get("module_name"),
            )
            for i in interactions
        ],
        pending_interaction=pending_interaction,
    )


@router.delete("/{workflow_run_id}")
async def delete_workflow(
    workflow_run_id: str,
    user_id: str = Depends(get_current_user_id)
):
    """Delete a workflow and all its events"""
    if not db:
        raise HTTPException(status_code=503, detail="Service not initialized")

    workflow = db.workflow_repo.get_workflow(workflow_run_id)
    if not workflow:
        raise HTTPException(status_code=404, detail="Workflow not found")

    db.delete_workflow(workflow_run_id)
    return {"message": "Workflow deleted", "workflow_run_id": workflow_run_id}


@router.post("/{workflow_run_id}/reset")
async def reset_workflow(
    workflow_run_id: str,
    user_id: str = Depends(get_current_user_id)
):
    """Reset a workflow - clear all events but keep workflow record"""
    if not db:
        raise HTTPException(status_code=503, detail="Service not initialized")

    workflow = db.workflow_repo.get_workflow(workflow_run_id)
    if not workflow:
        raise HTTPException(status_code=404, detail="Workflow not found")

    db.reset_workflow(workflow_run_id)
    return {"message": "Workflow reset", "workflow_run_id": workflow_run_id}


@router.get("/{workflow_run_id}/tokens")
async def get_workflow_tokens(
    workflow_run_id: str,
    user_id: str = Depends(get_current_user_id)
):
    """
    Get all token usage records for a workflow.

    Returns array of token usage events with step/module context.
    """
    if not db:
        raise HTTPException(status_code=503, detail="Service not initialized")

    workflow = db.workflow_repo.get_workflow(workflow_run_id)
    if not workflow:
        raise HTTPException(status_code=404, detail="Workflow not found")

    tokens = db.get_token_usage(workflow_run_id)
    return {"workflow_run_id": workflow_run_id, "tokens": tokens}


@router.get("/{workflow_run_id}/status-display")
async def get_workflow_status_display(
    workflow_run_id: str,
    user_id: str = Depends(get_current_user_id)
):
    """
    Get status display data for a workflow.

    Returns:
    - Workflow metadata (id, project_name, status, timestamps)
    - Dynamic fields resolved from workflow's status_display config
    - Layout for display arrangement
    """
    if not db:
        raise HTTPException(status_code=503, detail="Service not initialized")

    # Get basic workflow info
    workflow_info = db.get_workflow_status_display(workflow_run_id)
    if not workflow_info:
        raise HTTPException(status_code=404, detail="Workflow not found")

    # Get workflow config to find status_display settings
    workflow = db.workflow_repo.get_workflow(workflow_run_id)
    workflow_path = workflow.get("workflow_path")

    # Get current state
    module_outputs = db.get_module_outputs(workflow_run_id)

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
                position = db.get_workflow_position(workflow_run_id)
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


# Include routers in app
app.include_router(router)
app.include_router(auth_routes.router)


# =============================================================================
# Workflow Template Endpoints
# =============================================================================

@app.get("/workflow-templates")
async def list_workflow_templates(
    user_id: str = Depends(get_current_user_id),
    version_limit: int = 20
):
    """
    List available workflow templates for the current user.

    Returns templates with their source versions (excludes resolved versions).
    User must select a specific version to start a workflow.

    Args:
        version_limit: Maximum versions per template (default 20)

    Returns:
        templates: List of templates, each with:
            - template_name: Workflow template name
            - template_id: Template ID
            - versions: List of source versions (newest first)
                - workflow_version_id: Version ID to use when starting
                - created_at: When this version was created
                - content_hash: Hash of the workflow content
                - source_type: How it was uploaded (json, zip, stored)
    """
    if not db:
        raise HTTPException(status_code=503, detail="Service not initialized")

    # Get all templates for this user
    templates = list(db.workflow_templates.find(
        {"user_id": user_id},
        {"_id": 0, "workflow_template_id": 1, "workflow_template_name": 1, "created_at": 1}
    ))

    # For each template, get source versions (excludes resolved)
    result = []
    for template in templates:
        template_id = template.get("workflow_template_id")
        versions = db.get_raw_versions_for_template(template_id, limit=version_limit)

        if versions:
            result.append({
                "template_name": template.get("workflow_template_name"),
                "template_id": template_id,
                "versions": versions
            })

    return {"templates": result, "count": len(result)}


# =============================================================================
# Status Display Endpoints (for status TUI)
# =============================================================================

@app.get("/workflows/active")
async def get_active_workflows(
    user_id: str = Depends(get_current_user_id)
):
    """
    Get all active (running) workflows with status data for the current user.

    Used by status display app to show running workflows.
    Supports both WebUI (cookie auth) and CLI (X-Access-Key header).
    """
    if not db:
        raise HTTPException(status_code=503, detail="Service not initialized")

    workflows = db.get_active_workflows(user_id=user_id)
    return {"workflows": workflows, "count": len(workflows)}


@app.get("/workflows/all")
async def get_all_workflows(
    user_id: str = Depends(get_current_user_id),
    limit: int = 50,
    updated_since_hours: Optional[int] = Query(None, description="Filter to workflows updated in last N hours")
):
    """
    Get all workflows with full status data including display fields and tokens for the current user.

    Used by status display app to show all workflows (including completed).
    Returns complete data to avoid multiple API calls per workflow.
    Supports both WebUI (cookie auth) and CLI (X-Access-Key header).
    """
    if not db:
        raise HTTPException(status_code=503, detail="Service not initialized")

    from jinja2 import Environment, BaseLoader

    # Get workflows with optional time filter
    updated_since = None
    if updated_since_hours:
        updated_since = datetime.utcnow() - timedelta(hours=updated_since_hours)

    workflows = db.get_all_workflows(limit=limit, updated_since=updated_since, user_id=user_id)

    # Enrich each workflow with display fields and tokens
    enriched = []
    for wf in workflows:
        workflow_run_id = wf.get("workflow_run_id")

        # Get tokens
        tokens = db.get_token_usage(workflow_run_id)

        # Get display fields from workflow config (stored in workflow_versions)
        display_fields = []
        layout = []
        version_id = wf.get("current_workflow_version_id")

        if version_id:
            try:
                workflow_config = db.get_resolved_workflow(version_id)

                if workflow_config:
                    status_display_config = workflow_config.get('status_display', {})
                    fields_config = status_display_config.get('fields', [])
                    layout = status_display_config.get('layout', [])

                    # Get module outputs for template resolution
                    module_outputs = db.get_module_outputs(workflow_run_id)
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

def _serialize_file_doc(doc: Dict[str, Any]) -> Dict[str, Any]:
    """Serialize MongoDB file document for JSON response."""
    result = {}
    for key, value in doc.items():
        if key == '_id':
            # Convert ObjectId to string
            result['_id'] = str(value)
        elif hasattr(value, 'isoformat'):
            # Convert datetime to ISO string
            result[key] = value.isoformat()
        else:
            result[key] = value
    return result


@app.get("/workflow/{workflow_run_id}/files")
async def get_workflow_files(
    workflow_run_id: str,
    category: Optional[str] = Query(None, description="Filter by category: api_calls, outputs, root"),
    step_id: Optional[str] = Query(None, description="Filter by step_id"),
    since: Optional[str] = Query(None, description="ISO timestamp to fetch files created after"),
    user_id: str = Depends(get_current_user_id)
):
    """
    Get all files for a workflow run.

    Used by TUI FileManager to sync files to local filesystem.
    Supports incremental sync via 'since' parameter.

    Response includes workflow_state for FileManager to know when to stop polling.
    """
    if not db:
        raise HTTPException(status_code=503, detail="Service not initialized")

    # Get files from database with filters
    files = db.file_repo.get_workflow_files(
        workflow_run_id, category=category, since=since, step_id=step_id
    )

    # Serialize for JSON response
    serialized_files = [_serialize_file_doc(f) for f in files]

    # Get workflow state for FileManager to know when to stop polling
    workflow = db.workflow_repo.get_workflow(workflow_run_id)
    workflow_state = None
    if workflow:
        status = workflow.get("status", "running")
        workflow_state = {
            "status": status,
            "current_step": workflow.get("current_step", ""),
            "current_step_name": workflow.get("current_step_name", "")
        }

    return {
        "files": serialized_files,
        "count": len(serialized_files),
        "workflow_state": workflow_state
    }


@app.get("/workflow/{workflow_run_id}/files/{file_id}")
async def get_workflow_file(
    workflow_run_id: str,
    file_id: str,
    user_id: str = Depends(get_current_user_id)
):
    """
    Get a specific file by ID.
    """
    if not db:
        raise HTTPException(status_code=503, detail="Service not initialized")

    file_doc = db.file_repo.get_workflow_file(file_id)

    if not file_doc:
        raise HTTPException(status_code=404, detail="File not found")

    # Verify file belongs to this workflow
    if file_doc.get('workflow_run_id') != workflow_run_id:
        raise HTTPException(status_code=404, detail="File not found")

    return _serialize_file_doc(file_doc)


@app.get("/workflow/{workflow_run_id}/api-calls")
async def list_api_calls(
    workflow_run_id: str,
    user_id: str = Depends(get_current_user_id)
):
    """
    List all API calls for a workflow run (grouped by group_id).
    """
    if not db:
        raise HTTPException(status_code=503, detail="Service not initialized")

    api_calls = db.file_repo.list_api_calls(workflow_run_id)
    return {"api_calls": api_calls, "count": len(api_calls)}


@app.get("/workflow/{workflow_run_id}/api-calls/{group_id}")
async def get_api_call_files(
    workflow_run_id: str,
    group_id: str,
    user_id: str = Depends(get_current_user_id)
):
    """
    Get all files for a specific API call.
    """
    if not db:
        raise HTTPException(status_code=503, detail="Service not initialized")

    files = db.file_repo.get_api_call_files(workflow_run_id, group_id)
    return {"files": list(files.values()), "count": len(files)}


# =============================================================================
# Config Endpoints
# =============================================================================

@app.get("/config/ignore-patterns")
async def get_ignore_patterns():
    """
    Get file ignore patterns for workflow packaging and hash computation.

    These patterns are used to exclude files from zip archives and hashing.
    Returns default patterns if none are configured in the database.
    """
    from .workflow_diff import DEFAULT_IGNORE_PATTERNS

    # Try to get from database config
    config = db.get_config("workflow.patterns", "ignore_patterns") if db else None

    if config and config.get("value"):
        patterns = config["value"]
    else:
        patterns = DEFAULT_IGNORE_PATTERNS

    return {
        "patterns": patterns,
        "source": "database" if config else "default"
    }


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

def _extract_zip_to_virtual_fs(zip_bytes: bytes) -> Dict[str, str]:
    """
    Extract a zip file to an in-memory virtual filesystem.

    Args:
        zip_bytes: Raw bytes of the zip file

    Returns:
        Dictionary mapping file paths to their content (as strings)

    Raises:
        ValueError: If zip extraction fails or contains invalid content
    """
    virtual_fs = {}

    try:
        with zipfile.ZipFile(io.BytesIO(zip_bytes), 'r') as zf:
            for name in zf.namelist():
                # Skip directories
                if name.endswith('/'):
                    continue

                # Normalize path (forward slashes, no leading ./)
                normalized = name.replace('\\', '/')
                while normalized.startswith('./'):
                    normalized = normalized[2:]

                # Read file content
                try:
                    content = zf.read(name)
                    # Try to decode as UTF-8 text
                    try:
                        virtual_fs[normalized] = content.decode('utf-8')
                    except UnicodeDecodeError:
                        # Binary files are stored as base64
                        virtual_fs[normalized] = base64.b64encode(content).decode('ascii')
                        logger.debug(f"Stored binary file as base64: {normalized}")
                except Exception as e:
                    logger.warning(f"Could not read file {name} from zip: {e}")

    except zipfile.BadZipFile as e:
        raise ValueError(f"Invalid zip file: {e}")
    except Exception as e:
        raise ValueError(f"Failed to extract zip: {e}")

    return virtual_fs


def _resolve_workflow_from_content(
    workflow_content: Any,
    entry_point: Optional[str]
) -> Tuple[Dict[str, Any], str, str]:
    """
    Resolve workflow from content (zip or JSON dict).

    Args:
        workflow_content: Either base64-encoded zip string or JSON dict
        entry_point: Path to main workflow file (required for zip)

    Returns:
        Tuple of (resolved_workflow, content_hash, source_type)

    Raises:
        ValueError: If content is invalid
        FileNotFoundError: If entry point not found in zip
    """
    if isinstance(workflow_content, dict):
        # Already resolved JSON
        # Compute hash from JSON string
        json_str = json.dumps(workflow_content, sort_keys=True)
        content_hash = f"sha256:{hashlib.sha256(json_str.encode()).hexdigest()}"
        return workflow_content, content_hash, "json"

    elif isinstance(workflow_content, str):
        # Base64 encoded zip
        try:
            zip_bytes = base64.b64decode(workflow_content)
        except Exception as e:
            raise ValueError(f"Invalid base64 encoding: {e}")

        # Compute hash from raw zip bytes
        content_hash = f"sha256:{hashlib.sha256(zip_bytes).hexdigest()}"

        # Extract to virtual filesystem
        virtual_fs = _extract_zip_to_virtual_fs(zip_bytes)
        logger.info(f"Extracted {len(virtual_fs)} files from zip")
        logger.info(f"Files in zip: {list(virtual_fs.keys())[:20]}...")  # Show first 20 files

        if not entry_point:
            raise ValueError("workflow_entry_point is required when workflow_content is a zip")

        logger.info(f"Entry point requested: '{entry_point}'")

        # Check if entry point exists in virtual_fs
        if entry_point in virtual_fs:
            logger.info(f"Entry point found directly: {entry_point}")
        else:
            logger.warning(f"Entry point NOT found directly. Available: {list(virtual_fs.keys())[:10]}")

        # Resolve all $refs
        resolver = WorkflowResolver(virtual_fs)
        try:
            resolved_workflow = resolver.resolve(entry_point)
        except FileNotFoundError as e:
            logger.error(f"FileNotFoundError resolving entry point: {e}")
            raise ValueError(f"Entry point not found: {e}")
        except Exception as e:
            raise ValueError(f"Failed to resolve workflow: {e}")

        return resolved_workflow, content_hash, "zip"

    else:
        raise ValueError(f"workflow_content must be string (base64 zip) or dict, got {type(workflow_content).__name__}")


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
