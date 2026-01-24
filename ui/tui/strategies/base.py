"""
Base Strategy class for interaction handling.
"""

from abc import ABC, abstractmethod
from contracts import InteractionRequest, InteractionResponse


class InteractionStrategy(ABC):
    """
    Abstract base class for interaction strategies.

    Each strategy handles a specific interaction type (text input, confirm,
    select from list, etc.) and encapsulates all the rendering and input
    collection logic for that type.
    """

    def __init__(self, handler):
        """
        Initialize strategy with reference to the parent handler.

        Args:
            handler: The CLIInteractionHandler instance (provides access to
                     shared state and mixin methods)
        """
        self.handler = handler

    @abstractmethod
    def handle(self, request: InteractionRequest) -> InteractionResponse:
        """
        Handle the interaction request.

        Args:
            request: The interaction request to handle

        Returns:
            InteractionResponse with user's input/selection
        """
        pass

    # Convenience accessors for handler methods (from mixins)
    def _log(self, message: str):
        self.handler._log(message)

    def _log_warning(self, message: str):
        self.handler._log_warning(message)

    def _prompt(self, prompt: str) -> str:
        return self.handler._prompt(prompt)

    def _prompt_multiline(self, prompt: str) -> str:
        return self.handler._prompt_multiline(prompt)
