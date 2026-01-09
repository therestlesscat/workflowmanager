"""
Pydantic Models for Workflow REST API

Request and response models for all API endpoints.

Contract Validation:
    Models that mirror contract dataclasses should declare:
        __contract__ = ContractClass  # Links to the contract dataclass
        __contract_exclude__ = {'field'}  # Optional: fields to skip in validation

    This enables automatic validation at server startup via contract_validation.py
"""

from datetime import datetime
from typing import Dict, Any, List, Optional, Union
from enum import Enum
from pydantic import BaseModel, Field, model_validator

# Import contracts for validation bindings
from contracts.interactions import (
    InteractionRequest as ContractInteractionRequest,
    InteractionResponse as ContractInteractionResponse,
)


# =============================================================================
# Enums
# =============================================================================

class WorkflowStatus(str, Enum):
    """Workflow execution status"""
    CREATED = "created"
    PROCESSING = "processing"
    AWAITING_INPUT = "awaiting_input"
    COMPLETED = "completed"
    ERROR = "error"


class ApiInteractionType(str, Enum):
    """Types of user interactions (Pydantic version for API serialization)"""
    TEXT_INPUT = "text_input"
    SELECT_FROM_STRUCTURED = "select_from_structured"
    REVIEW_GROUPED = "review_grouped"
    FILE_INPUT = "file_input"
    FILE_DOWNLOAD = "file_download"
    FORM_INPUT = "form_input"
    # Workflow-level interactions (handled by workflow manager, not modules)
    RESUME_CHOICE = "resume_choice"
    RETRY_OPTIONS = "retry_options"


# =============================================================================
# Common Models
# =============================================================================

class ApiSelectOption(BaseModel):
    """Option in a selection list (Pydantic version for API serialization)"""
    id: str
    label: str
    description: str = ""
    metadata: Dict[str, Any] = Field(default_factory=dict)


class ApiInteractionRequest(BaseModel):
    """Request for user interaction (Pydantic version for API serialization)"""
    __contract__ = ContractInteractionRequest

    interaction_id: str
    interaction_type: ApiInteractionType
    title: str = ""
    prompt: str = ""
    description: str = ""

    # For selections
    options: List[ApiSelectOption] = Field(default_factory=list)
    min_selections: int = 1
    max_selections: int = 1
    allow_custom: bool = False
    default_selection: Optional[Union[int, List[int]]] = None

    # For structured display
    groups: Dict[str, Any] = Field(default_factory=dict)
    display_data: Dict[str, Any] = Field(default_factory=dict)

    # For text input
    multiline: bool = False
    placeholder: str = ""
    default_value: str = ""
    allow_empty: bool = False

    # For confirm
    yes_label: str = "Yes"
    no_label: str = "No"
    default_confirm: Optional[bool] = None

    # For FILE_INPUT
    accepted_types: List[str] = Field(default_factory=list)
    multiple_files: bool = False
    base_path: str = ""

    # Context
    context: Dict[str, Any] = Field(default_factory=dict)
    extra_options: List[ApiSelectOption] = Field(default_factory=list)

    # Schema for client-side resolution
    resolver_schema: Optional[Dict[str, Any]] = None

    # For FILE_DOWNLOAD (server sends file for TUI to write)
    file_content: Optional[Any] = None
    file_name: str = ""
    file_content_type: str = "text"
    file_destination: str = "root"

    # For FORM_INPUT
    form_schema: Dict[str, Any] = Field(default_factory=dict)
    form_type: str = ""
    form_defaults: List[Dict[str, Any]] = Field(default_factory=list)


class WorkflowProgress(BaseModel):
    """Progress information"""
    current_step: Optional[str] = None
    current_module: Optional[str] = None
    completed_steps: List[str] = Field(default_factory=list)
    total_steps: int = 0
    step_index: int = 0


# =============================================================================
# Request Models
# =============================================================================

class StartWorkflowRequest(BaseModel):
    """
    Request to start or resume a workflow.

    Two modes of operation:
    1. Upload workflow content:
       - str: Base64 encoded zip file containing workflow folder
       - dict: Pre-resolved workflow JSON (all $refs already expanded)
       - Creates a new version automatically
    2. Use stored version:
       - Provide workflow_version_id from /workflow-templates endpoint
       - Server loads that specific version
       - If resolutions exist, server selects appropriate flattened version

    When using zip mode (string), workflow_entry_point specifies the main
    workflow file path within the zip (e.g., "workflow_v3.json").

    Workflow run is identified by: user_id (from access key) + project_name + workflow_name
    - project_name: User-provided unique project identifier (e.g., "my_video_project")

    All outputs are stored in the database, not filesystem.
    """
    project_name: str  # Unique project identifier within user + template scope
    workflow_content: Optional[Union[str, Dict[str, Any]]] = None  # Workflow: base64 zip or JSON dict
    workflow_version_id: Optional[str] = None  # Specific version ID from /workflow-templates
    workflow_entry_point: Optional[str] = None  # Path to main workflow file within zip
    ai_config: Optional[Dict[str, Any]] = None  # AI config dict with api_key
    force_new: bool = False  # Force new workflow even if one exists
    capabilities: List[str] = Field(default_factory=list)  # Client capabilities for resolution selection

    @model_validator(mode='after')
    def check_workflow_source(self) -> 'StartWorkflowRequest':
        """Validate workflow source is provided."""
        has_content = self.workflow_content and (
            isinstance(self.workflow_content, str) or
            (isinstance(self.workflow_content, dict) and self.workflow_content)
        )
        has_version_id = bool(self.workflow_version_id)

        if not has_content and not has_version_id:
            raise ValueError("Either workflow_content or workflow_version_id must be provided")

        if isinstance(self.workflow_content, str) and not self.workflow_entry_point:
            raise ValueError("workflow_entry_point is required when workflow_content is a zip (base64 string)")

        return self


class InteractionResponseData(BaseModel):
    """User's response to an interaction"""
    __contract__ = ContractInteractionResponse
    __contract_exclude__ = {'interaction_id'}  # Provided by RespondRequest wrapper

    value: Optional[Any] = None
    selected_indices: List[Any] = Field(default_factory=list)  # Can be int, str, or list (for nested)
    selected_options: List[Dict[str, Any]] = Field(default_factory=list)
    custom_value: Optional[str] = None
    cancelled: bool = False
    retry_requested: bool = False
    retry_groups: List[str] = Field(default_factory=list)
    retry_feedback: str = ""  # User feedback for retry
    jump_back_requested: bool = False
    jump_back_target: str = ""
    # FILE_DOWNLOAD response fields
    file_written: bool = False
    file_path: str = ""
    file_error: str = ""
    # FORM_INPUT response fields
    form_data: List[Dict[str, Any]] = Field(default_factory=list)


class RespondRequest(BaseModel):
    """Request to respond to an interaction"""
    workflow_run_id: str
    interaction_id: str
    response: InteractionResponseData


class RetryRequest(BaseModel):
    """Request to retry a module with optional feedback"""
    workflow_run_id: str
    target_module: str
    feedback: Optional[str] = None


class ResumeWorkflowRequest(BaseModel):
    """
    Optional request body for resume endpoint.

    Can be used in two ways:
    1. Simple resume: No content, loads stored workflow definition
    2. Resume with update: Provide new workflow_content to update before resuming

    When workflow_content is provided:
    - Server compares with stored version
    - If changed, returns requires_confirmation with version diff
    - Client must call /resume/confirm to proceed with the update
    """
    # Optional workflow content for "resume with update"
    workflow_content: Optional[Union[Dict[str, Any], str]] = None  # JSON dict or base64-encoded ZIP
    workflow_entry_point: Optional[str] = None  # Required for ZIP files

    # AI configuration override
    ai_config: Optional[Dict[str, Any]] = None

    # Client capabilities for resolution selection
    capabilities: List[str] = Field(default_factory=list)


# =============================================================================
# Response Models
# =============================================================================

class WorkflowResponse(BaseModel):
    """Standard workflow response"""
    workflow_run_id: str
    status: WorkflowStatus
    message: str = ""
    progress: Optional[WorkflowProgress] = None
    interaction_request: Optional[ApiInteractionRequest] = None
    result: Optional[Dict[str, Any]] = None
    error: Optional[str] = None


class WorkflowStatusResponse(BaseModel):
    """Response for status query"""
    workflow_run_id: str
    project_path: str
    workflow_name: str
    status: WorkflowStatus
    progress: WorkflowProgress
    interaction_request: Optional[ApiInteractionRequest] = None
    created_at: datetime
    updated_at: datetime


class EventResponse(BaseModel):
    """Single event in event list"""
    event_id: str
    event_type: str
    timestamp: datetime
    step_id: Optional[str] = None
    module_name: Optional[str] = None
    data: Dict[str, Any] = Field(default_factory=dict)


class EventsResponse(BaseModel):
    """Response for events query"""
    workflow_run_id: str
    events: List[EventResponse]
    total_count: int


# =============================================================================
# SSE Streaming Models
# =============================================================================

# =============================================================================
# Interaction History Models
# =============================================================================

class CompletedInteraction(BaseModel):
    """A completed interaction with request and response paired"""
    interaction_id: str
    request: Dict[str, Any]  # Full InteractionRequest data
    response: Dict[str, Any]  # Full InteractionResponseData
    timestamp: datetime
    step_id: Optional[str] = None
    module_name: Optional[str] = None


class InteractionHistoryResponse(BaseModel):
    """Response for interaction history endpoint"""
    workflow_run_id: str
    interactions: List[CompletedInteraction]
    pending_interaction: Optional[ApiInteractionRequest] = None


# =============================================================================
# SSE Streaming Models
# =============================================================================

class SSEEventType(str, Enum):
    """Types of SSE events for workflow streaming"""
    STARTED = "started"           # Module execution started
    PROGRESS = "progress"         # Progress update (tokens, elapsed time)
    INTERACTION = "interaction"   # User input needed (complete InteractionRequest)
    COMPLETE = "complete"         # Workflow/module completed
    ERROR = "error"               # Error occurred
    CANCELLED = "cancelled"       # Request was cancelled
    # State streaming events
    STATE_SNAPSHOT = "state_snapshot"  # Full state snapshot (on connect)
    STATE_UPDATE = "state_update"      # Incremental state update


class SSEEvent(BaseModel):
    """Server-Sent Event data"""
    type: SSEEventType
    data: Dict[str, Any] = Field(default_factory=dict)

    def to_sse(self) -> str:
        """Format as SSE message"""
        import json
        return f"event: {self.type.value}\ndata: {json.dumps(self.data)}\n\n"
