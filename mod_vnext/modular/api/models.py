"""
Pydantic Models for Workflow REST API

Request and response models for all API endpoints.
"""

from datetime import datetime
from typing import Dict, Any, List, Optional, Union
from enum import Enum
from pydantic import BaseModel, Field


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


class InteractionType(str, Enum):
    """Types of user interactions"""
    TEXT_INPUT = "text_input"
    CONFIRM = "confirm"
    SELECT_FROM_LIST = "select_from_list"
    SELECT_FROM_STRUCTURED = "select_from_structured"
    REVIEW_GROUPED = "review_grouped"
    FILE_INPUT = "file_input"


# =============================================================================
# Common Models
# =============================================================================

class SelectOption(BaseModel):
    """Option in a selection list"""
    id: str
    label: str
    description: str = ""
    metadata: Dict[str, Any] = Field(default_factory=dict)


class InteractionRequest(BaseModel):
    """Request for user interaction"""
    interaction_id: str
    interaction_type: InteractionType
    title: str = ""
    prompt: str = ""
    description: str = ""

    # For selections
    options: List[SelectOption] = Field(default_factory=list)
    min_selections: int = 1
    max_selections: int = 1
    allow_custom: bool = False
    default_selection: Optional[int] = None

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

    # Context
    context: Dict[str, Any] = Field(default_factory=dict)
    extra_options: List[SelectOption] = Field(default_factory=list)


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
    """Request to start or resume a workflow"""
    project_path: str
    workflow_path: str  # Path to workflow JSON
    workflow_name: str = "default"
    ai_config_path: Optional[str] = None
    force_new: bool = False  # Force new workflow even if one exists


class InteractionResponseData(BaseModel):
    """User's response to an interaction"""
    value: Optional[Any] = None
    selected_indices: List[Any] = Field(default_factory=list)  # Can be int, str, or list (for nested)
    selected_options: List[Dict[str, Any]] = Field(default_factory=list)
    custom_value: Optional[str] = None
    cancelled: bool = False
    retry_requested: bool = False
    retry_groups: List[str] = Field(default_factory=list)
    jump_back_requested: bool = False
    jump_back_target: str = ""


class RespondRequest(BaseModel):
    """Request to respond to an interaction"""
    workflow_id: str
    interaction_id: str
    response: InteractionResponseData


class RetryRequest(BaseModel):
    """Request to retry a module with optional feedback"""
    workflow_id: str
    target_module: str
    feedback: Optional[str] = None


# =============================================================================
# Response Models
# =============================================================================

class WorkflowResponse(BaseModel):
    """Standard workflow response"""
    workflow_id: str
    status: WorkflowStatus
    message: str = ""
    progress: Optional[WorkflowProgress] = None
    interaction_request: Optional[InteractionRequest] = None
    result: Optional[Dict[str, Any]] = None
    error: Optional[str] = None


class WorkflowStatusResponse(BaseModel):
    """Response for status query"""
    workflow_id: str
    project_path: str
    workflow_name: str
    status: WorkflowStatus
    progress: WorkflowProgress
    interaction_request: Optional[InteractionRequest] = None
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
    workflow_id: str
    events: List[EventResponse]
    total_count: int


# =============================================================================
# Internal Models (for processor)
# =============================================================================

class ExecutionContext(BaseModel):
    """Context passed to workflow processor"""
    workflow_id: str
    project_path: str
    workflow_path: str
    ai_config: Dict[str, Any] = Field(default_factory=dict)
    services: Dict[str, Any] = Field(default_factory=dict)

    class Config:
        arbitrary_types_allowed = True


class ModuleExecutionResult(BaseModel):
    """Result from executing a single module"""
    success: bool
    outputs: Dict[str, Any] = Field(default_factory=dict)
    needs_interaction: bool = False
    interaction_request: Optional[InteractionRequest] = None
    error: Optional[str] = None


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


class SSEEvent(BaseModel):
    """Server-Sent Event data"""
    type: SSEEventType
    data: Dict[str, Any] = Field(default_factory=dict)

    def to_sse(self) -> str:
        """Format as SSE message"""
        import json
        return f"event: {self.type.value}\ndata: {json.dumps(self.data)}\n\n"


class StreamStartRequest(BaseModel):
    """Request to start streaming workflow execution"""
    workflow_id: str
    interaction_id: Optional[str] = None  # For responding to interaction
    response: Optional[InteractionResponseData] = None  # User's response
