"""
Handler Contracts - Abstract base class for interaction handlers.

This defines the interface that UI implementations must provide.
The workflow engine depends on this interface, not on concrete implementations.
"""

from abc import ABC, abstractmethod
from .interactions import InteractionRequest, InteractionResponse


class InteractionHandler(ABC):
    """
    Abstract base class for handling user interactions.

    Subclasses implement how interactions are presented to users
    (CLI, Web API, GUI, etc.)

    The workflow manager accepts an InteractionHandler via dependency injection,
    allowing different UI implementations to be plugged in.
    """

    @abstractmethod
    def handle(self, request: InteractionRequest) -> InteractionResponse:
        """
        Handle an interaction request and return the user's response.

        Args:
            request: The interaction request from a module

        Returns:
            InteractionResponse with user's input
        """
        pass
