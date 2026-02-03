"""
Interaction Contracts - Shared DTOs for user interactions.

These dataclasses define the contract between:
- Workflow engine (produces InteractionRequest, consumes InteractionResponse)
- UI layer (consumes InteractionRequest, produces InteractionResponse)

Both server/ and tui/ import from here.
"""

from typing import Dict, Any, List, Optional, Union
from dataclasses import dataclass, field
from enum import Enum


class InteractionType(Enum):
    """Types of user interactions that modules can request"""
    TEXT_INPUT = "text_input"
    SELECT_FROM_STRUCTURED = "select_from_structured"
    REVIEW_GROUPED = "review_grouped"
    FILE_INPUT = "file_input"
    FILE_DOWNLOAD = "file_download"  # Server sends file content for TUI to write
    FORM_INPUT = "form_input"  # Schema-driven form for structured input
    MEDIA_GENERATION = "media_generation"  # Generate and select media (images/videos)
    # Workflow-level interactions (handled by workflow manager, not modules)
    RESUME_CHOICE = "resume_choice"
    RETRY_OPTIONS = "retry_options"


@dataclass
class SelectOption:
    """A single option in a selection list"""
    id: str
    label: str
    description: str = ""
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class InteractionRequest:
    """
    Request for user interaction from a module.

    This is returned by modules that need user input, containing all the
    information needed to render the UI without doing any rendering itself.
    """
    interaction_type: InteractionType
    interaction_id: str  # Unique ID for this interaction (for response matching)

    # Display information
    title: str = ""

    # For SELECT_FROM_STRUCTURED
    options: List[SelectOption] = field(default_factory=list)
    min_selections: int = 1
    max_selections: int = 1
    allow_custom: bool = False
    default_selection: Optional[Union[int, List[int]]] = None

    # For grouped/structured data display
    groups: Dict[str, Any] = field(default_factory=dict)
    display_data: Dict[str, Any] = field(default_factory=dict)

    # For TEXT_INPUT
    multiline: bool = False
    placeholder: str = ""
    default_value: str = ""
    allow_empty: bool = False

    # For CONFIRM
    yes_label: str = "Yes"
    no_label: str = "No"
    default_confirm: Optional[bool] = None

    # For FILE_INPUT
    accepted_types: List[str] = field(default_factory=list)
    multiple_files: bool = False
    base_path: str = ""

    # For FILE_DOWNLOAD (server sends file for TUI to write)
    file_content: Any = None  # Content to write (string or dict/list for JSON)
    file_name: str = ""  # Target filename
    file_content_type: str = "text"  # "json" or "text"
    file_destination: str = "root"  # "root" (project folder) or "ws" (ws subfolder)

    # For FORM_INPUT
    form_schema: Dict[str, Any] = field(default_factory=dict)  # JSON Schema for input fields per item
    form_type: str = ""  # Form type identifier (e.g., "table")
    form_defaults: List[Dict[str, Any]] = field(default_factory=list)  # Default values array, one per data item

    # Context (for UI to show progress/location)
    context: Dict[str, Any] = field(default_factory=dict)

    # Additional options (jump back, retry, etc.)
    extra_options: List[SelectOption] = field(default_factory=list)

    # Schema specifying which fields TUI should resolve with item-level data
    # Format: {"type": "object", "properties": {"field": {"resolver": "client"}}}
    resolver_schema: Optional[Dict[str, Any]] = None


@dataclass
class InteractionResponse:
    """
    User's response to an interaction request.

    This is passed back to the module's execute_with_response() method.
    """
    interaction_id: str  # Must match the request's interaction_id

    # Response data (varies by interaction type)
    value: Any = None  # For TEXT_INPUT: string, CONFIRM: bool, SELECT: indices
    selected_indices: List[int] = field(default_factory=list)
    selected_options: List[Dict[str, Any]] = field(default_factory=list)

    # For custom input
    custom_value: Optional[str] = None

    # Special actions
    cancelled: bool = False
    retry_requested: bool = False
    retry_groups: List[str] = field(default_factory=list)
    retry_feedback: str = ""  # User feedback for retry
    jump_back_requested: bool = False
    jump_back_target: str = ""

    # For FILE_DOWNLOAD response
    file_written: bool = False  # True if file was successfully written
    file_path: str = ""  # Absolute path where file was written
    file_error: str = ""  # Error message if write failed

    # For FORM_INPUT response
    form_data: List[Dict[str, Any]] = field(default_factory=list)  # Submitted form values, one per data item

    # For MEDIA_GENERATION response
    selected_content_id: Optional[str] = None  # ID of selected generated content
    selected_content: Optional[Dict[str, Any]] = None  # Full data of selected content
    generations: Dict[str, List[Dict[str, Any]]] = field(default_factory=dict)  # All generations by prompt key

    # For validation
    action_id: Optional[str] = None  # Which action triggered this response (e.g., "continue", "retry")
    confirmed_warnings: List[str] = field(default_factory=list)  # List of validation IDs user confirmed to proceed
