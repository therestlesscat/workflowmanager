"""
Virtual Workflow Execution API routes.

Provides endpoints for running modules in virtual context using isolated MongoDB.
This module keeps legacy virtual endpoints that have not yet moved into
dedicated path-based route packages.

The virtual database state is transferred as a gzip-compressed, base64-encoded
string to minimize bandwidth usage.
"""

from fastapi import APIRouter

from backend.db.virtual import VirtualDatabase
from backend.workflow_engine.models import VirtualWorkflowResponse, WorkflowResponse

# Use /workflow prefix - mirrors production endpoint structure
router = APIRouter(prefix="/workflow", tags=["workflow"])

def to_virtual_response(
    response: WorkflowResponse,
    vdb: VirtualDatabase,
    virtual_run_id: str,
) -> VirtualWorkflowResponse:
    """Convert WorkflowResponse to VirtualWorkflowResponse with virtual fields.
    
    Adds virtual-specific fields at root level:
    - virtual_run_id: The workflow run ID for subsequent requests
    - virtual_db: Compressed database state (opaque, for sending back)
    - state: Current module outputs as plain dict (for UI to read)
    """
    return VirtualWorkflowResponse(
        # Copy all base WorkflowResponse fields
        workflow_run_id=response.workflow_run_id,
        status=response.status,
        message=response.message,
        progress=response.progress,
        interaction_request=response.interaction_request,
        result=response.result,
        error=response.error,
        validation_errors=response.validation_errors,
        validation_warnings=response.validation_warnings,
        # Add virtual-specific fields
        virtual_run_id=virtual_run_id,
        virtual_db=vdb.export_state(),
        state=vdb.state_repo.get_module_outputs(virtual_run_id),
    )
