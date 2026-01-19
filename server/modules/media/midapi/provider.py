"""
MidAPI Provider - MidJourney image generation via MidAPI service

MidAPI provides access to MidJourney's image generation capabilities.
API Documentation: https://docs.midapi.ai/

Supported operations:
- txt2img: Text-to-image generation
- vary: Create variations of existing MidJourney images
- img2vid: Generate video from MidJourney image (mj_video)

Note: img2img is not currently supported. MidAPI's vary feature
works only with images generated through MidAPI.
"""

import os
import time
import logging
import requests
from typing import Any, Dict, List, Optional

from ..base import (
    MediaProviderBase,
    GenerationResult,
    ProgressCallback,
    AuthenticationError,
    InsufficientCreditsError,
    RateLimitError,
    GenerationError,
    TimeoutError,
)
from ..registry import register

logger = logging.getLogger(__name__)

# API Configuration
MIDAPI_BASE_URL = "https://api.midapi.ai/api/v1/mj"
POLL_INTERVAL_SECONDS = 2
MAX_POLL_TIMEOUT_SECONDS = 300  # 5 minutes
MAX_POLL_ATTEMPTS = MAX_POLL_TIMEOUT_SECONDS // POLL_INTERVAL_SECONDS


@register("midjourney")
class MidAPIProvider(MediaProviderBase):
    """
    MidJourney provider via MidAPI service.

    Requires MIDAPI_API_KEY environment variable.
    """

    def __init__(self):
        self.api_key = os.environ.get("MIDAPI_API_KEY")
        if not self.api_key:
            logger.warning("MIDAPI_API_KEY not set in environment")

    @property
    def provider_id(self) -> str:
        return "midjourney"

    def _get_headers(self) -> Dict[str, str]:
        """Get authorization headers for API requests."""
        if not self.api_key:
            raise AuthenticationError("MIDAPI_API_KEY not configured")
        return {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json"
        }

    def _handle_response_error(self, response: requests.Response) -> None:
        """Handle HTTP error responses from MidAPI."""
        status_code = response.status_code

        try:
            error_data = response.json()
            error_msg = error_data.get("msg", response.text)
        except Exception:
            error_msg = response.text

        if status_code == 401:
            raise AuthenticationError(f"Invalid API key: {error_msg}")
        elif status_code == 402:
            raise InsufficientCreditsError(f"Insufficient credits: {error_msg}")
        elif status_code == 429:
            raise RateLimitError(f"Rate limited: {error_msg}", retry_after=60)
        elif status_code == 455:
            raise GenerationError(f"Service maintenance: {error_msg}")
        elif status_code >= 400:
            raise GenerationError(f"API error ({status_code}): {error_msg}")

    def _poll_for_result(
        self,
        task_id: str,
        progress_callback: Optional[ProgressCallback] = None
    ) -> Dict[str, Any]:
        """
        Poll for generation result until complete or timeout.

        Args:
            task_id: MidAPI task ID to poll
            progress_callback: Optional callback for progress updates

        Returns:
            Complete task result data

        Raises:
            TimeoutError: If polling exceeds MAX_POLL_TIMEOUT_SECONDS
            GenerationError: If generation fails
        """
        start_time = time.time()
        poll_count = 0

        while poll_count < MAX_POLL_ATTEMPTS:
            elapsed_ms = int((time.time() - start_time) * 1000)

            # Call progress callback
            if progress_callback:
                progress_callback(elapsed_ms, f"Generating... ({poll_count * POLL_INTERVAL_SECONDS}s)")

            # Make status request
            response = requests.get(
                f"{MIDAPI_BASE_URL}/record-info",
                params={"taskId": task_id},
                headers=self._get_headers()
            )

            self._handle_response_error(response)
            result = response.json()

            if result.get("code") != 200:
                raise GenerationError(f"Status check failed: {result.get('msg')}")

            data = result.get("data", {})
            success_flag = data.get("successFlag")

            # Check status
            # 0 = generating, 1 = success, 2 = failed, 3 = generation failed
            if success_flag == 1:
                # Success
                if progress_callback:
                    progress_callback(elapsed_ms, "Complete!")
                return data
            elif success_flag in (2, 3):
                # Failed
                error_msg = data.get("errorMessage") or "Generation failed"
                raise GenerationError(error_msg)
            # else: still generating, continue polling

            time.sleep(POLL_INTERVAL_SECONDS)
            poll_count += 1

        # Timeout
        raise TimeoutError(
            f"Generation timed out after {MAX_POLL_TIMEOUT_SECONDS} seconds"
        )

    def txt2img(
        self,
        prompt: str,
        params: Dict[str, Any],
        progress_callback: Optional[ProgressCallback] = None
    ) -> GenerationResult:
        """
        Generate images from a text prompt using MidJourney.

        Args:
            prompt: Text description of desired image
            params: Generation parameters:
                - aspect_ratio: str (e.g., "16:9", "1:1")
                - speed: str ("relaxed", "fast", "turbo")
                - version: str (e.g., "7", "6.1", "niji6")
                - stylization: int (0-1000, multiples of 50)
                - weirdness: int (0-3000, multiples of 100)
                - variety: int (0-100, increment by 5) - diversity control
            progress_callback: Optional callback for progress updates

        Returns:
            GenerationResult with image URLs
        """
        # Build request payload
        payload = {
            "taskType": "mj_txt2img",
            "prompt": prompt[:2000],  # Max 2000 chars
        }

        # Map params to MidAPI format
        if "aspect_ratio" in params:
            payload["aspectRatio"] = params["aspect_ratio"]
        if "speed" in params:
            payload["speed"] = params["speed"]
        if "version" in params:
            payload["version"] = str(params["version"])
        if "stylization" in params:
            payload["stylization"] = params["stylization"]
        if "weirdness" in params:
            payload["weirdness"] = params["weirdness"]
        if "variety" in params:
            payload["variety"] = params["variety"]

        logger.info(f"[MidAPI] Starting txt2img generation")

        # Make generation request
        response = requests.post(
            f"{MIDAPI_BASE_URL}/generate",
            json=payload,
            headers=self._get_headers()
        )

        self._handle_response_error(response)
        result = response.json()

        if result.get("code") != 200:
            raise GenerationError(f"Generation request failed: {result.get('msg')}")

        task_id = result.get("data", {}).get("taskId")
        if not task_id:
            raise GenerationError("No task ID returned from API")

        logger.info(f"[MidAPI] Task created: {task_id}")

        # Poll for result
        task_result = self._poll_for_result(task_id, progress_callback)

        # Extract URLs from result
        result_info = task_result.get("resultInfoJson", {})
        result_urls = result_info.get("resultUrls", [])
        urls = [item.get("resultUrl") for item in result_urls if item.get("resultUrl")]

        logger.info(f"[MidAPI] Generation complete: {len(urls)} images")

        return GenerationResult(
            urls=urls,
            raw_response=task_result,
            provider_task_id=task_id
        )

    def img2img(
        self,
        source_image: str,
        prompt: str,
        params: Dict[str, Any],
        progress_callback: Optional[ProgressCallback] = None
    ) -> GenerationResult:
        """
        Not supported by MidAPI in the traditional sense.

        For image variations, use the vary() method instead.

        Raises:
            NotImplementedError: Always
        """
        raise NotImplementedError(
            "MidAPI does not support traditional img2img. "
            "Use vary() to create variations of MidJourney-generated images."
        )

    def vary(
        self,
        task_id: str,
        image_index: int,
        progress_callback: Optional[ProgressCallback] = None
    ) -> GenerationResult:
        """
        Create variations of a previously generated MidJourney image.

        This uses MidAPI's generateVary endpoint to create variations
        of an existing MidJourney generation.

        Args:
            task_id: Previous MidAPI task ID to vary from
            image_index: Which image from the grid to vary (0-3)
            progress_callback: Optional callback for progress updates

        Returns:
            GenerationResult with variation URLs
        """
        # Build request payload
        payload = {
            "taskId": task_id,
            "imageIndex": image_index
        }

        logger.info(f"[MidAPI] Starting variation for task {task_id}, index {image_index}")

        # Make variation request
        response = requests.post(
            f"{MIDAPI_BASE_URL}/generateVary",
            json=payload,
            headers=self._get_headers()
        )

        self._handle_response_error(response)
        result = response.json()

        if result.get("code") != 200:
            raise GenerationError(f"Variation request failed: {result.get('msg')}")

        new_task_id = result.get("data", {}).get("taskId")
        if not new_task_id:
            raise GenerationError("No task ID returned from API")

        logger.info(f"[MidAPI] Variation task created: {new_task_id}")

        # Poll for result
        task_result = self._poll_for_result(new_task_id, progress_callback)

        # Extract URLs from result
        result_info = task_result.get("resultInfoJson", {})
        result_urls = result_info.get("resultUrls", [])
        urls = [item.get("resultUrl") for item in result_urls if item.get("resultUrl")]

        logger.info(f"[MidAPI] Variation complete: {len(urls)} images")

        return GenerationResult(
            urls=urls,
            raw_response=task_result,
            provider_task_id=new_task_id
        )

    def img2vid(
        self,
        source_image: str,
        prompt: str,
        params: Dict[str, Any],
        progress_callback: Optional[ProgressCallback] = None
    ) -> GenerationResult:
        """
        Generate video from a MidJourney image.

        Note: The source image must be a URL from a previous MidAPI generation.
        External images are not currently supported.

        Args:
            source_image: URL of MidAPI-generated image
            prompt: Text description for video motion
            params: Video parameters:
                - motion: str ("high" or "low") - motion intensity
                - hd: bool - use mj_video_hd for higher quality
                - batch_size: int (1, 2, or 4) - number of videos to generate
            progress_callback: Optional callback for progress updates

        Returns:
            GenerationResult with video URLs
        """
        # Determine task type
        use_hd = params.get("hd", False)
        task_type = "mj_video_hd" if use_hd else "mj_video"

        # Build request payload
        payload = {
            "taskType": task_type,
            "prompt": prompt[:2000] if prompt else "",
            "fileUrl": source_image,
        }

        # Add optional parameters
        if "motion" in params:
            payload["motion"] = params["motion"]
        if "batch_size" in params:
            payload["videoBatchSize"] = params["batch_size"]

        logger.info(f"[MidAPI] Starting {task_type} generation")

        # Make generation request
        response = requests.post(
            f"{MIDAPI_BASE_URL}/generate",
            json=payload,
            headers=self._get_headers()
        )

        self._handle_response_error(response)
        result = response.json()

        if result.get("code") != 200:
            raise GenerationError(f"Video generation request failed: {result.get('msg')}")

        task_id = result.get("data", {}).get("taskId")
        if not task_id:
            raise GenerationError("No task ID returned from API")

        logger.info(f"[MidAPI] Video task created: {task_id}")

        # Poll for result
        task_result = self._poll_for_result(task_id, progress_callback)

        # Extract URLs from result
        result_info = task_result.get("resultInfoJson", {})
        result_urls = result_info.get("resultUrls", [])
        urls = [item.get("resultUrl") for item in result_urls if item.get("resultUrl")]

        logger.info(f"[MidAPI] Video generation complete: {len(urls)} videos")

        return GenerationResult(
            urls=urls,
            raw_response=task_result,
            provider_task_id=task_id
        )
