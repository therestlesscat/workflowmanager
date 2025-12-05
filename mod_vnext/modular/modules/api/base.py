"""
LLM Provider Base Classes - Abstractions for swappable API providers

This module defines the base interfaces and data structures used by all LLM providers.
Each provider (OpenAI, Anthropic, etc.) implements LLMProviderBase and handles all
provider-specific logic internally.
"""

from abc import ABC, abstractmethod
from typing import Any, Dict, List, Optional
from dataclasses import dataclass, field
from enum import Enum


class ContentType(Enum):
    """Types of content that can appear in messages"""
    TEXT = "text"
    IMAGE_PATH = "image_path"      # Local file path to image
    IMAGE_URL = "image_url"        # Remote URL to image
    IMAGE_BASE64 = "image_base64"  # Already base64-encoded image data


@dataclass
class MessageContent:
    """
    Single piece of content within a message.

    Supports text and images. Images can be specified as:
    - Local file path (IMAGE_PATH) - will be encoded by provider
    - Remote URL (IMAGE_URL) - passed directly to API
    - Base64 data (IMAGE_BASE64) - already encoded

    Attributes:
        type: The content type
        value: Text content, file path, URL, or base64 data
        detail: For images, quality level ("auto", "low", "high")
    """
    type: ContentType
    value: str
    detail: Optional[str] = None  # For images: "auto", "low", "high"


@dataclass
class Message:
    """
    A message with role and content (can be multimodal).

    Content is a list of MessageContent items, allowing mixed text and images
    in any order within a single message.

    Attributes:
        role: Message role - "system", "user", or "assistant"
        content: List of content pieces (text, images, etc.)
    """
    role: str  # "system", "user", "assistant"
    content: List[MessageContent] = field(default_factory=list)

    @classmethod
    def text(cls, role: str, text: str) -> 'Message':
        """
        Convenience: create a text-only message.

        Args:
            role: Message role ("system", "user", "assistant")
            text: The text content

        Returns:
            Message with single text content
        """
        return cls(role=role, content=[MessageContent(ContentType.TEXT, text)])

    @classmethod
    def with_image(cls, role: str, text: str, image_path: str, detail: str = "auto") -> 'Message':
        """
        Convenience: create a message with text followed by an image.

        Args:
            role: Message role
            text: Text content
            image_path: Path to local image file
            detail: Image quality ("auto", "low", "high")

        Returns:
            Message with text and image content
        """
        return cls(role=role, content=[
            MessageContent(ContentType.TEXT, text),
            MessageContent(ContentType.IMAGE_PATH, image_path, detail)
        ])

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'Message':
        """
        Create a Message from a dictionary (e.g., from workflow JSON).

        Supports formats:
        - {"role": "user", "content": "text"}  # Simple text
        - {"role": "user", "content": [{"type": "text", "value": "..."}]}  # Array format

        Args:
            data: Dictionary with role and content

        Returns:
            Message object
        """
        role = data.get("role", "user")
        content_data = data.get("content", "")

        # Simple string content
        if isinstance(content_data, str):
            return cls(role=role, content=[MessageContent(ContentType.TEXT, content_data)])

        # Array of content items
        if isinstance(content_data, list):
            content_list = []
            for item in content_data:
                if isinstance(item, str):
                    content_list.append(MessageContent(ContentType.TEXT, item))
                elif isinstance(item, dict):
                    item_type = item.get("type", "text")
                    value = item.get("value", item.get("content", ""))
                    detail = item.get("detail")

                    # Map string type to ContentType enum
                    type_map = {
                        "text": ContentType.TEXT,
                        "image_path": ContentType.IMAGE_PATH,
                        "image_url": ContentType.IMAGE_URL,
                        "image_base64": ContentType.IMAGE_BASE64,
                        # Legacy support
                        "image": ContentType.IMAGE_PATH,
                    }
                    content_type = type_map.get(item_type, ContentType.TEXT)
                    content_list.append(MessageContent(content_type, value, detail))

            return cls(role=role, content=content_list)

        # Fallback: convert to string
        return cls(role=role, content=[MessageContent(ContentType.TEXT, str(content_data))])


class LLMProviderBase(ABC):
    """
    Base interface for all LLM providers.

    Each provider implementation:
    - Lives in its own folder under providers/ with models.json
    - Handles all provider-specific logic (message format, images, etc.)
    - Validates parameters against model capabilities
    - Returns a standardized response dict

    Providers must implement:
    - provider_id: Unique identifier string
    - get_model_capabilities(): Load from models.json
    - call(): Make the actual API call
    """

    @property
    @abstractmethod
    def provider_id(self) -> str:
        """
        Unique identifier for this provider.

        Examples: "openai", "anthropic", "google"
        """
        pass

    @abstractmethod
    def get_model_capabilities(self, model: str) -> Dict[str, Any]:
        """
        Get capabilities for a specific model.

        Loads from the provider's models.json file.

        Args:
            model: Model identifier (e.g., "gpt-4o", "claude-sonnet-4-20250514")

        Returns:
            Dict with:
            - api_endpoint: Which API endpoint to use
            - supports: Dict of supported features and their constraints
        """
        pass

    @abstractmethod
    def call(
        self,
        model: str,
        messages: List[Message],
        context: Any,
        temperature: Optional[float] = None,
        max_tokens: Optional[int] = None,
        output_schema: Optional[Dict[str, Any]] = None,
        metadata: Optional[Dict[str, Any]] = None,
        api_key: Optional[str] = None,
        **kwargs  # Provider-specific parameters
    ) -> Dict[str, Any]:
        """
        Make an API call to the LLM provider.

        The provider handles:
        - Converting Message objects to provider-specific format
        - Processing images (encoding local files, formatting URLs)
        - Validating parameters against model capabilities
        - Making the actual API call
        - Standardizing the response

        Args:
            model: Model identifier
            messages: List of Message objects
            context: Execution context (has logger, services, router)
            temperature: Sampling temperature
            max_tokens: Maximum tokens to generate
            output_schema: JSON schema for structured output
            metadata: Request metadata for logging
            api_key: API key (defaults to env var)
            **kwargs: Provider-specific parameters (e.g., reasoning_effort for OpenAI)

        Returns:
            Dict with:
            - content: str - The generated text response
            - usage: Dict - Token usage info (format varies by provider)
            - raw_response: Any - Original response object for debugging
        """
        pass

    def validate_kwargs(
        self,
        kwargs: Dict[str, Any],
        capabilities: Dict[str, Any],
        context: Any
    ) -> Dict[str, Any]:
        """
        Validate and filter kwargs based on model capabilities.

        This is a helper method that providers can use. It:
        - Removes unsupported parameters with a warning
        - Clamps numeric values to valid ranges
        - Validates enum values

        Args:
            kwargs: Parameters to validate
            capabilities: Model capabilities dict
            context: Execution context for logging

        Returns:
            Validated kwargs dict
        """
        supports = capabilities.get("supports", {})
        validated = {}

        for key, value in kwargs.items():
            # Skip None values
            if value is None:
                continue

            cap = supports.get(key)

            if cap is False:
                # Explicitly not supported
                context.logger.warning(f"Model does not support '{key}', ignoring")
                continue
            elif cap is None:
                # Not in supports dict - check if it's a common param
                # Allow through params that aren't feature-specific
                if key in ('output_schema', 'metadata', 'api_key'):
                    validated[key] = value
                else:
                    context.logger.debug(f"Unknown parameter '{key}', passing through")
                    validated[key] = value
            elif cap is True:
                # Supported with no constraints
                validated[key] = value
            elif isinstance(cap, dict):
                # Has constraints
                if "values" in cap:
                    # Enum constraint
                    if value not in cap["values"]:
                        default = cap.get("default")
                        context.logger.warning(
                            f"Invalid {key}={value}, valid values: {cap['values']}. "
                            f"Using default: {default}"
                        )
                        if default is not None:
                            validated[key] = default
                    else:
                        validated[key] = value
                else:
                    # Numeric constraints
                    if "min" in cap and value < cap["min"]:
                        context.logger.warning(
                            f"{key}={value} below min {cap['min']}, clamping"
                        )
                        validated[key] = cap["min"]
                    elif "max" in cap and value > cap["max"]:
                        context.logger.warning(
                            f"{key}={value} above max {cap['max']}, clamping"
                        )
                        validated[key] = cap["max"]
                    else:
                        validated[key] = value

        return validated
