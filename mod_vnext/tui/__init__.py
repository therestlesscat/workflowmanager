"""
TUI (Terminal User Interface) Package

This package contains all terminal/console rendering logic for user interactions.
It's separate from the core modular engine to allow:
- Different UI implementations (CLI, Web, GUI)
- Clean separation of concerns
- Easier testing of core logic without UI

Components:
- InteractionHandler: Abstract base for handling user interactions
- CLIInteractionHandler: Console-based interaction rendering
- APIInteractionHandler: For web API mode (stores request, returns control)
"""

from .interaction_handler import (
    InteractionHandler,
    CLIInteractionHandler,
    APIInteractionHandler
)

__all__ = [
    'InteractionHandler',
    'CLIInteractionHandler',
    'APIInteractionHandler'
]
