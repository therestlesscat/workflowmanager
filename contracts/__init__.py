"""
Contracts - Shared interfaces and DTOs for the workflow system.

This package contains the contracts that both the workflow engine (server/)
and UI layers (tui/) depend on. By extracting these to a separate package,
we enable:

1. Clean separation of concerns
2. Independent packaging of client and server
3. Clear dependency direction (both depend on contracts, not on each other)

Usage:
    from contracts import (
        # Interactions
        InteractionType,
        SelectOption,
        InteractionRequest,
        InteractionResponse,

        # Events
        EventType,
        MessageLevel,
        WorkflowEvent,

        # Handlers
        InteractionHandler,
    )
"""

# Interaction types
from .interactions import (
    InteractionType,
    SelectOption,
    InteractionRequest,
    InteractionResponse,
)

# Event types
from .events import (
    EventType,
    MessageLevel,
    WorkflowEvent,
)

# Handler interface
from .handlers import InteractionHandler

# Template validation
from .template_validator import TemplateValidator, TemplateValidationResult

__all__ = [
    # Interactions
    'InteractionType',
    'SelectOption',
    'InteractionRequest',
    'InteractionResponse',

    # Events
    'EventType',
    'MessageLevel',
    'WorkflowEvent',

    # Handlers
    'InteractionHandler',

    # Template validation
    'TemplateValidator',
    'TemplateValidationResult',
]
