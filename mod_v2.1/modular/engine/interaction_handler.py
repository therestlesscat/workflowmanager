"""
Interaction Handler - Abstract base class for user interactions.

This module defines the interface for handling user interactions.
Concrete implementations (CLI, Web, GUI) should be in separate packages.

The workflow manager uses an InteractionHandler to:
1. Get interaction requests from modules
2. Delegate UI rendering to the handler
3. Return responses to modules
"""

from abc import ABC, abstractmethod
from typing import Optional
from .module_interface import InteractionRequest, InteractionResponse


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
