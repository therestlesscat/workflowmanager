"""
TUI (Terminal User Interface) Package

This package contains all terminal/console rendering logic for user interactions.
It's separate from the core modular engine to allow:
- Different UI implementations (CLI, Web, GUI)
- Clean separation of concerns
- Easier testing of core logic without UI

Components:
- CLIInteractionHandler: Console-based interaction rendering
- APIInteractionHandler: For web API mode (stores request, returns control)
- EventRenderer: Renders WorkflowEvents with colors to console
- run_workflow_cli: Event-driven CLI workflow runner (generator-based)
- run_workflow_http: HTTP API client workflow runner (connects to server.py)
- Colors: ANSI color codes for terminal output

Shared contracts (InteractionHandler, InteractionRequest, etc.) are in contracts/
"""

# Import from extracted modules
from .colors import Colors, LEVEL_COLORS, hex_to_ansi_fg, hex_to_ansi_swatch
from .event_renderer import EventRenderer
from .workflow_runner import run_workflow_cli, run_workflow_http, load_ai_config
from .api_handler import APIInteractionHandler

# Import the new strategy-based handler (preferred)
from .handler import CLIInteractionHandler

# Also import strategies for direct use if needed
from .strategies import (
    InteractionStrategy,
    InputMixin,
    ColorMixin,
    SchemaRenderMixin,
    RetryableMixin,
    TextInputStrategy,
    ConfirmStrategy,
    SelectFromListStrategy,
    SelectFromStructuredStrategy,
    ReviewGroupedStrategy,
    ResumeChoiceStrategy,
    RetryOptionsStrategy,
    FileInputStrategy,
)

__all__ = [
    # Core handlers
    'CLIInteractionHandler',
    'APIInteractionHandler',

    # Event rendering
    'EventRenderer',

    # Colors and utilities
    'Colors',
    'LEVEL_COLORS',
    'hex_to_ansi_fg',
    'hex_to_ansi_swatch',

    # Workflow runners
    'load_ai_config',
    'run_workflow_cli',
    'run_workflow_http',

    # Strategy pattern components
    'InteractionStrategy',
    'InputMixin',
    'ColorMixin',
    'SchemaRenderMixin',
    'RetryableMixin',
    'TextInputStrategy',
    'ConfirmStrategy',
    'SelectFromListStrategy',
    'SelectFromStructuredStrategy',
    'ReviewGroupedStrategy',
    'ResumeChoiceStrategy',
    'RetryOptionsStrategy',
    'FileInputStrategy',
]
