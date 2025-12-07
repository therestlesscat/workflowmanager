"""
Event Contracts - Shared DTOs for workflow events.

These define the contract for events emitted by the workflow engine
and consumed by UI layers for rendering progress/status.
"""

from typing import Dict, Any, Optional, TYPE_CHECKING
from dataclasses import dataclass, field
from enum import Enum

if TYPE_CHECKING:
    from .interactions import InteractionRequest


class MessageLevel(Enum):
    """Message severity/style levels for UI rendering"""
    DEBUG = "debug"      # Gray/dim - verbose info
    INFO = "info"        # Default color - normal messages
    SUCCESS = "success"  # Green - completion/success
    WARNING = "warning"  # Yellow - warnings
    ERROR = "error"      # Red - errors
    HEADER = "header"    # Bold/highlighted - section headers
    MUTED = "muted"      # Dim - less important info


class EventType(Enum):
    """Types of events emitted by workflow manager"""
    # Informational events
    MESSAGE = "message"           # General message to display
    PROGRESS = "progress"         # Progress update (step X of Y)
    STATUS = "status"             # Status change (loading, processing, etc.)

    # Module execution events
    MODULE_START = "module_start"     # Module execution starting
    MODULE_COMPLETE = "module_complete"  # Module finished
    MODULE_ERROR = "module_error"     # Module failed

    # Workflow events
    WORKFLOW_START = "workflow_start"
    WORKFLOW_COMPLETE = "workflow_complete"
    WORKFLOW_ERROR = "workflow_error"

    # User interaction required
    NEEDS_INPUT = "needs_input"   # Workflow needs user input to continue

    # Data events
    DATA_SAVED = "data_saved"     # Data was saved to file
    DATA_LOADED = "data_loaded"   # Data was loaded from file


@dataclass
class WorkflowEvent:
    """
    Event emitted by workflow manager for UI consumption.

    The manager yields these events, UI decides how to render them.
    This enables both CLI and web API modes from the same manager.
    """
    event_type: EventType

    # Message content
    message: str = ""
    level: MessageLevel = MessageLevel.INFO

    # For PROGRESS events
    current_step: int = 0
    total_steps: int = 0
    step_name: str = ""

    # For MODULE_* events
    module_id: str = ""
    module_name: str = ""

    # For NEEDS_INPUT - contains the full InteractionRequest
    interaction_request: Optional['InteractionRequest'] = None

    # For DATA_* events
    file_path: str = ""
    data_type: str = ""  # "state", "output", "cache", etc.

    # For errors
    error: Optional[str] = None
    traceback: Optional[str] = None

    # Additional context
    context: Dict[str, Any] = field(default_factory=dict)

    # Timestamp (set automatically)
    timestamp: Optional[str] = None

    def __post_init__(self):
        if self.timestamp is None:
            from datetime import datetime
            self.timestamp = datetime.now().isoformat()
