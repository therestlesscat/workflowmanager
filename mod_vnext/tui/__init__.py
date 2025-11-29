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

Note: The abstract InteractionHandler base class is in modular.engine.interaction_handler
"""

from .interaction_handler import (
    CLIInteractionHandler,
    APIInteractionHandler
)

__all__ = [
    'CLIInteractionHandler',
    'APIInteractionHandler'
]
