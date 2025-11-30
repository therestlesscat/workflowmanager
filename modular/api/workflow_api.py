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
import logging
from typing import Optional
from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware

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
# API Router
# =============================================================================

from fastapi import APIRouter
router = APIRouter(prefix="/workflow", tags=["workflow"])


@router.post("/start", response_model=WorkflowResponse)
async def start_workflow(request: StartWorkflowRequest):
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
    logger.info(f"[API REQUEST] POST /workflow/start - project={request.project_path}, force_new={request.force_new}")

    if not processor:
        raise HTTPException(status_code=503, detail="Service not initialized")

    # Load AI config if path provided
    ai_config = {}
    if request.ai_config_path:
        ai_config = _load_ai_config(request.ai_config_path)

    result = processor.start_workflow(
        project_path=request.project_path,
        workflow_path=request.workflow_path,
        workflow_name=request.workflow_name,
        ai_config=ai_config,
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

    result = processor.respond(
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

    result = processor.retry(
        workflow_id=request.workflow_id,
        target_module=request.target_module,
        feedback=request.feedback
    )

    elapsed_ms = (time.time() - start_time) * 1000
    logger.info(f"[API RESPONSE] POST /workflow/retry - status={result.status}, elapsed={elapsed_ms:.0f}ms")

    return result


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


@router.post("/{workflow_id}/status-update")
async def update_workflow_status_data(workflow_id: str, updates: dict):
    """
    Update status display data for a workflow.

    Used by workflow client to send status updates (duration, theme, aesthetic, etc.)
    """
    if not db:
        raise HTTPException(status_code=503, detail="Service not initialized")

    workflow = db.get_workflow(workflow_id)
    if not workflow:
        raise HTTPException(status_code=404, detail="Workflow not found")

    db.update_status(workflow_id, updates)
    return {"message": "Status updated", "workflow_id": workflow_id}


@router.post("/{workflow_id}/token-update")
async def update_workflow_tokens(
    workflow_id: str,
    last_call_tokens: dict,
    session_tokens: dict,
    total_tokens: dict
):
    """
    Update token usage for a workflow.

    Used by workflow client to send token usage updates.
    """
    if not db:
        raise HTTPException(status_code=503, detail="Service not initialized")

    workflow = db.get_workflow(workflow_id)
    if not workflow:
        raise HTTPException(status_code=404, detail="Workflow not found")

    db.update_tokens(workflow_id, last_call_tokens, session_tokens, total_tokens)
    return {"message": "Tokens updated", "workflow_id": workflow_id}


@router.get("/{workflow_id}/status-display")
async def get_workflow_status_display(workflow_id: str):
    """
    Get full status display data for a workflow.

    Returns all data needed for status display including:
    - Workflow metadata
    - Current step/module
    - Status updates (duration, theme, aesthetic, etc.)
    - Token usage
    """
    if not db:
        raise HTTPException(status_code=503, detail="Service not initialized")

    status_display = db.get_workflow_status_display(workflow_id)
    if not status_display:
        raise HTTPException(status_code=404, detail="Workflow not found")

    return status_display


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
async def get_all_workflows(limit: int = 50):
    """
    Get all workflows with status data.

    Used by status display app to show all workflows (including completed).
    """
    if not db:
        raise HTTPException(status_code=503, detail="Service not initialized")

    workflows = db.get_all_workflows(limit=limit)
    return {"workflows": workflows, "count": len(workflows)}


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
