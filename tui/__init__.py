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

Note: The abstract InteractionHandler base class is in modular.engine.interaction_handler
"""

from .interaction_handler import (
    CLIInteractionHandler,
    APIInteractionHandler,
    EventRenderer,
    Colors,
    LEVEL_COLORS,
    load_ai_config,
    run_workflow_cli,
    run_workflow_http
)

__all__ = [
    'CLIInteractionHandler',
    'APIInteractionHandler',
    'EventRenderer',
    'Colors',
    'LEVEL_COLORS',
    'load_ai_config',
    'run_workflow_cli',
    'run_workflow_http'
]
