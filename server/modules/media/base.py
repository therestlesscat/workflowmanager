"""
Media Provider Base Class - Abstraction for media generation providers

This module defines the base interface for all media generation providers
(MidJourney/MidAPI, Leonardo, etc.). Each provider implements the same
interface for text-to-image, image-to-image, and image-to-video operations.
"""

from abc import ABC, abstractmethod
from typing import Any, Callable, Dict, List, Optional, Tuple
from dataclasses import dataclass


# Type alias for progress callback
# (elapsed_ms: int, message: str) -> None
ProgressCallback = Callable[[int, str], None]


@dataclass
class GenerationResult:
    """
    Result from a media generation operation.

    Attributes:
        urls: List of generated content URLs
        raw_response: Full response from provider for storage
        provider_task_id: Provider's task/generation ID
    """
    urls: List[str]
    raw_response: Dict[str, Any]
    provider_task_id: Optional[str] = None


class MediaProviderBase(ABC):
    """
    Base interface for all media generation providers.

    Each provider implementation:
    - Lives in its own folder under modules/media/{provider}/
    - Handles all provider-specific logic (auth, API format, polling)
    - Returns standardized GenerationResult

    Providers must implement:
    - provider_id: Unique identifier string
    - txt2img: Generate images from text prompt
    - img2img: Generate variations from existing image
    - img2vid: Generate video from image (if supported)
    """

    @property
    @abstractmethod
    def provider_id(self) -> str:
        """
        Unique identifier for this provider.

        Examples: "midjourney", "leonardo"
        """
        pass

    @abstractmethod
    def txt2img(
        self,
        prompt: str,
        params: Dict[str, Any],
        progress_callback: Optional[ProgressCallback] = None
    ) -> GenerationResult:
        """
        Generate images from a text prompt.

        Args:
            prompt: Text description of desired image
            params: Provider-specific parameters (aspect_ratio, style, etc.)
            progress_callback: Optional callback for progress updates
                Called with (elapsed_ms, message) during polling

        Returns:
            GenerationResult with URLs and metadata

        Raises:
            ProviderError: On API errors (auth, rate limit, etc.)
        """
        pass

    @abstractmethod
    def img2img(
        self,
        source_image: str,
        prompt: str,
        params: Dict[str, Any],
        progress_callback: Optional[ProgressCallback] = None
    ) -> GenerationResult:
        """
        Generate image variations from an existing image.

        Args:
            source_image: URL or ID of source image
            prompt: Text description for variation guidance
            params: Provider-specific parameters
            progress_callback: Optional callback for progress updates

        Returns:
            GenerationResult with URLs and metadata

        Raises:
            ProviderError: On API errors
            NotImplementedError: If provider doesn't support this operation
        """
        pass

    @abstractmethod
    def img2vid(
        self,
        source_image: str,
        prompt: str,
        params: Dict[str, Any],
        progress_callback: Optional[ProgressCallback] = None
    ) -> GenerationResult:
        """
        Generate video from an image.

        Args:
            source_image: URL or ID of source image
            prompt: Text description for video motion
            params: Provider-specific parameters
            progress_callback: Optional callback for progress updates

        Returns:
            GenerationResult with video URLs and metadata

        Raises:
            ProviderError: On API errors
            NotImplementedError: If provider doesn't support this operation
        """
        pass


class ProviderError(Exception):
    """
    Base exception for provider errors.

    Attributes:
        message: Human-readable error message
        error_code: Provider-specific error code
        retry_after: Seconds to wait before retry (for rate limits)
    """

    def __init__(
        self,
        message: str,
        error_code: Optional[str] = None,
        retry_after: Optional[int] = None
    ):
        super().__init__(message)
        self.message = message
        self.error_code = error_code
        self.retry_after = retry_after


class AuthenticationError(ProviderError):
    """Raised when API authentication fails (invalid/missing API key)."""
    pass


class InsufficientCreditsError(ProviderError):
    """Raised when account has insufficient credits."""
    pass


class RateLimitError(ProviderError):
    """Raised when rate limit is exceeded."""
    pass


class GenerationError(ProviderError):
    """Raised when generation fails (content policy, invalid params, etc.)."""
    pass


class TimeoutError(ProviderError):
    """Raised when generation times out."""
    pass
