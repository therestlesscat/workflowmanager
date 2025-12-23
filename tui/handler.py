"""
TUI Interaction Handler - CLI-based interaction handling using Strategy pattern.

This is the refactored version that uses strategies for each interaction type.
"""

from typing import Dict, Any, Optional, List
import sys
import os

# Set up paths for imports
_script_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _script_dir not in sys.path:
    sys.path.insert(0, _script_dir)

# Import shared contracts
from contracts import (
    InteractionType,
    InteractionRequest,
    InteractionResponse,
    InteractionHandler,
)

# Import colors
from .colors import Colors

# Import strategies
from .strategies import (
    TextInputStrategy,
    ConfirmStrategy,
    SelectFromListStrategy,
    SelectFromStructuredStrategy,
    ReviewGroupedStrategy,
    ResumeChoiceStrategy,
    RetryOptionsStrategy,
    FileInputStrategy,
    FileDownloadStrategy,
)

# Import mixins for shared functionality
from .strategies.mixins import (
    InputMixin,
    ColorMixin,
    SchemaRenderMixin,
    RetryableMixin,
)


class CLIInteractionHandler(InteractionHandler, SchemaRenderMixin, RetryableMixin):
    """
    CLI-based interaction handler using Strategy pattern.

    Routes interaction requests to appropriate strategy classes while
    providing shared functionality through mixins.
    """

    def __init__(self, context=None, project_folder: str = None):
        """
        Initialize CLI interaction handler.

        Args:
            context: ExecutionContext with router and logger
            project_folder: Path to project folder for resolving relative file paths
        """
        self.context = context
        self.router = getattr(context, 'router', None) if context else None
        self.logger = getattr(context, 'logger', None) if context else None
        self.project_folder = project_folder

        # Initialize strategies
        self._strategies = {
            InteractionType.TEXT_INPUT: TextInputStrategy(self),
            InteractionType.CONFIRM: ConfirmStrategy(self),
            InteractionType.SELECT_FROM_LIST: SelectFromListStrategy(self),
            InteractionType.SELECT_FROM_STRUCTURED: SelectFromStructuredStrategy(self),
            InteractionType.REVIEW_GROUPED: ReviewGroupedStrategy(self),
            InteractionType.RESUME_CHOICE: ResumeChoiceStrategy(self),
            InteractionType.RETRY_OPTIONS: RetryOptionsStrategy(self),
            InteractionType.FILE_INPUT: FileInputStrategy(self),
            InteractionType.FILE_DOWNLOAD: FileDownloadStrategy(self),
        }

    def handle(self, request: InteractionRequest) -> InteractionResponse:
        """Route to appropriate strategy based on interaction type."""
        strategy = self._strategies.get(request.interaction_type)

        if strategy:
            return strategy.handle(request)

        # Unknown type - return cancelled
        return InteractionResponse(
            interaction_id=request.interaction_id,
            cancelled=True
        )

    # ========================================================================
    # InputMixin methods (used by strategies via self.handler)
    # ========================================================================

    def _log(self, message: str):
        """Log a message using logger or print."""
        if self.logger:
            self.logger.info(message)
        else:
            print(message)

    def _log_warning(self, message: str):
        """Log a warning."""
        if self.logger:
            self.logger.warning(message)
        else:
            print(f"Warning: {message}")

    def _prompt(self, prompt: str) -> str:
        """Get user input via router or standard input."""
        if self.router:
            return self.router.prompt(prompt)
        return input(prompt).strip()

    def _prompt_multiline(self, prompt: str) -> str:
        """Get multiline input."""
        if self.router and hasattr(self.router, 'prompt'):
            return self.router.prompt(prompt, multiline=True)

        try:
            from prompt_toolkit import prompt as pt_prompt
            from prompt_toolkit.key_binding import KeyBindings

            kb = KeyBindings()

            @kb.add('escape', 'enter')
            @kb.add('c-d')
            def _(event):
                event.current_buffer.validate_and_handle()

            result = pt_prompt(prompt, multiline=True, key_bindings=kb)
            return result.strip()
        except ImportError:
            return input(prompt).strip()

    def _get_multiline_input(self) -> str:
        """Get multiline input from user."""
        try:
            from prompt_toolkit import prompt as pt_prompt
            from prompt_toolkit.key_binding import KeyBindings

            kb = KeyBindings()

            @kb.add('escape', 'enter')
            @kb.add('c-d')
            def _(event):
                event.current_buffer.validate_and_handle()

            result = pt_prompt("> ", multiline=True, key_bindings=kb)
            return result.strip()
        except ImportError:
            return input("> ").strip()
