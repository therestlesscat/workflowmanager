"""
Abstract base class for AI API providers.
"""

from abc import ABC, abstractmethod
from typing import List, Dict, Optional
import threading


class BaseAIProvider(ABC):
    """Abstract base class for AI providers (OpenAI, Claude, etc.)."""

    @abstractmethod
    def call_api(
        self,
        messages: List[Dict],
        response_format: Optional[Dict] = None,
        cancel_event: Optional[threading.Event] = None
    ) -> str:
        """
        Call the AI API with the given messages.

        Args:
            messages: List of message dicts with 'role' and 'content'
            response_format: Optional response format specification (for structured output)
            cancel_event: Optional threading.Event to check for cancellation

        Returns:
            str: The response content

        Raises:
            KeyboardInterrupt: If cancel_event is set
            Exception: On API errors
        """
        pass
    @abstractmethod
    def get_provider_name(self) -> str:
        """
        Get the provider name for display purposes.

        Returns:
            str: Provider name (e.g., "OpenAI (Chat Completions)", "Claude (Anthropic)")
        """
        pass

