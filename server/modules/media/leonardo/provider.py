"""
Leonardo Provider - Leonardo AI image and video generation

Leonardo AI provides image and video generation with various models.
API Documentation: https://docs.leonardo.ai/

Supported operations:
- txt2img: Text-to-image generation with multiple models (SDXL, Phoenix, Flux)
- img2img: Image-to-image with init_image_id and strength
- img2vid: Generate video from image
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
LEONARDO_BASE_URL = "https://cloud.leonardo.ai/api/rest/v1"
POLL_INTERVAL_SECONDS = 2
MAX_POLL_TIMEOUT_SECONDS = 300  # 5 minutes
MAX_POLL_ATTEMPTS = MAX_POLL_TIMEOUT_SECONDS // POLL_INTERVAL_SECONDS

# Available base models (sd_version)
# These are the primary model selectors
BASE_MODELS = [
    "v1_5",           # SD 1.5
    "v2",             # SD 2.x
    "v3",             # SD 3.x
    "SDXL_0_8",       # SDXL 0.8
    "SDXL_0_9",       # SDXL 0.9
    "SDXL_1_0",       # SDXL 1.0
    "SDXL_LIGHTNING", # SDXL Lightning (fast)
    "PHOENIX",        # Leonardo Phoenix
    "FLUX",           # Flux base
    "FLUX_DEV",       # Flux Dev
    "KINO_2_0",       # Kino 2.0
]

# Available style presets
STYLE_PRESETS = [
    "ANIME", "BOKEH", "CINEMATIC", "CREATIVE", "DYNAMIC",
    "ENVIRONMENT", "FASHION", "FILM", "FOOD", "GENERAL",
    "HDR", "ILLUSTRATION", "LEONARDO", "LONG_EXPOSURE",
    "MACRO", "MINIMALISTIC", "MONOCHROME", "MOODY", "NONE",
    "NEUTRAL", "PHOTOGRAPHY", "PORTRAIT", "RAYTRACED",
    "RENDER_3D", "RETRO", "SKETCH_BW", "SKETCH_COLOR",
    "STOCK_PHOTO", "VIBRANT", "UNPROCESSED"
]

# Video models
VIDEO_MODELS = [
    "MOTION2",       # Motion 2.0
    "MOTION2FAST",   # Motion 2.0 Fast
    "VEO3",          # VEO 3
    "VEO3FAST",      # VEO 3 Fast
    "KLING2_1",      # Kling 2.1
    "KLING2_5",      # Kling 2.5
]

# Prompt ID to Model ID mapping
# Maps workflow prompt keys to Leonardo model UUIDs
PROMPT_MODEL_MAP: Dict[str, str] = {
    "phoenix_1_0": "de7d3faf-762f-48e0-b3b7-9d0ac3a3fcf3",  # Leonardo Phoenix 1.0
    "anime_xl": "e71a1c2f-4f80-4800-934f-2c68979d8cc8",      # Leonardo Anime XL
}

# Dimension mapping for aspect ratio + quality combinations
# Format: (aspect_ratio, quality) -> (width, height)
# All dimensions are multiples of 8 as required by Leonardo API
DIMENSION_MAP: Dict[tuple, tuple] = {
    # 1:1 Square
    ("1:1", "low"): (512, 512),
    ("1:1", "balanced"): (768, 768),
    ("1:1", "high"): (1024, 1024),
    # 16:9 Landscape
    ("16:9", "low"): (512, 288),
    ("16:9", "balanced"): (768, 432),
    ("16:9", "high"): (1344, 768),
    # 9:16 Portrait
    ("9:16", "low"): (288, 512),
    ("9:16", "balanced"): (432, 768),
    ("9:16", "high"): (768, 1344),
    # 4:3
    ("4:3", "low"): (512, 384),
    ("4:3", "balanced"): (768, 576),
    ("4:3", "high"): (1024, 768),
    # 3:4
    ("3:4", "low"): (384, 512),
    ("3:4", "balanced"): (576, 768),
    ("3:4", "high"): (768, 1024),
    # 3:2
    ("3:2", "low"): (576, 384),
    ("3:2", "balanced"): (768, 512),
    ("3:2", "high"): (1152, 768),
    # 2:3
    ("2:3", "low"): (384, 576),
    ("2:3", "balanced"): (512, 768),
    ("2:3", "high"): (768, 1152),
}


@register("leonardo")
class LeonardoProvider(MediaProviderBase):
    """
    Leonardo AI provider for image and video generation.

    Requires LEONARDO_API_KEY environment variable.

    Model Selection:
    - Use 'model' param with values like "PHOENIX", "FLUX", "SDXL_1_0"
    - These map to Leonardo's sd_version parameter
    - For custom fine-tuned models, use 'model_id' with the UUID
    """

    def __init__(self):
        self.api_key = os.environ.get("LEONARDO_API_KEY")
        if not self.api_key:
            logger.warning("LEONARDO_API_KEY not set in environment")

    @property
    def provider_id(self) -> str:
        return "leonardo"

    def _get_headers(self) -> Dict[str, str]:
        """Get authorization headers for API requests."""
        if not self.api_key:
            raise AuthenticationError("LEONARDO_API_KEY not configured")
        return {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json"
        }

    def _handle_response_error(self, response: requests.Response) -> None:
        """Handle HTTP error responses from Leonardo API."""
        status_code = response.status_code

        try:
            error_data = response.json()
            # Leonardo returns errors in various formats
            error_msg = (
                error_data.get("error", {}).get("message") or
                error_data.get("message") or
                error_data.get("error") or
                response.text
            )
        except Exception:
            error_msg = response.text

        if status_code == 401:
            raise AuthenticationError(f"Invalid API key: {error_msg}")
        elif status_code == 402:
            raise InsufficientCreditsError(f"Insufficient credits: {error_msg}")
        elif status_code == 429:
            raise RateLimitError(f"Rate limited: {error_msg}", retry_after=60)
        elif status_code >= 400:
            raise GenerationError(f"API error ({status_code}): {error_msg}")

    def _poll_for_generation(
        self,
        generation_id: str,
        progress_callback: Optional[ProgressCallback] = None
    ) -> Dict[str, Any]:
        """
        Poll for generation result until complete or timeout.

        Args:
            generation_id: Leonardo generation ID to poll
            progress_callback: Optional callback for progress updates

        Returns:
            Complete generation data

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
                f"{LEONARDO_BASE_URL}/generations/{generation_id}",
                headers=self._get_headers()
            )

            self._handle_response_error(response)
            result = response.json()

            # Leonardo uses nested structure
            generation = result.get("generations_by_pk", {})
            status = generation.get("status")

            if status == "COMPLETE":
                if progress_callback:
                    progress_callback(elapsed_ms, "Complete!")
                return generation
            elif status == "FAILED":
                raise GenerationError("Generation failed")
            # else: PENDING, continue polling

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
        Generate images from a text prompt using Leonardo AI.

        Args:
            prompt: Text description of desired image
            params: Generation parameters:
                - prompt_id: str - Used for model lookup via PROMPT_MODEL_MAP
                - model: str - base model (PHOENIX, FLUX, SDXL_1_0, etc.)
                - model_id: str - UUID for custom fine-tuned model (optional, overrides model)
                - aspect_ratio: str - Combined with quality for dimension lookup
                - quality: str - "low", "balanced", "high"
                - num_images: int (1-8)
                - width: int (32-1536, multiple of 8) - Used if no aspect_ratio/quality
                - height: int (32-1536, multiple of 8) - Used if no aspect_ratio/quality
                - guidance_scale: float (1-20)
                - num_inference_steps: int (10-60)
                - seed: int
                - preset_style: str (ANIME, CINEMATIC, PHOTOGRAPHY, etc.)
                - negative_prompt: str
                - alchemy: bool
                - photo_real: bool
                - photo_real_version: str (v1, v2)
            progress_callback: Optional callback for progress updates

        Returns:
            GenerationResult with image URLs
        """
        # Resolve dimensions from aspect_ratio + quality, or use explicit width/height
        aspect_ratio = params.get("aspect_ratio")
        quality = params.get("quality", "balanced")

        if aspect_ratio and (aspect_ratio, quality) in DIMENSION_MAP:
            width, height = DIMENSION_MAP[(aspect_ratio, quality)]
        else:
            width = params.get("width", 1024)
            height = params.get("height", 768)

        # Build request payload
        payload = {
            "prompt": prompt,
            "num_images": params.get("num_images", 4),
            "width": width,
            "height": height,
        }

        # Model selection priority:
        # 1. Explicit model_id (UUID) - highest priority
        # 2. Explicit model (sd_version)
        # 3. Lookup from prompt_id via PROMPT_MODEL_MAP
        if "model_id" in params:
            # Custom fine-tuned model by UUID
            payload["modelId"] = params["model_id"]
        elif "model" in params:
            # Base model by name (maps to sd_version)
            payload["sd_version"] = params["model"]
        elif "prompt_id" in params and params["prompt_id"] in PROMPT_MODEL_MAP:
            # Lookup model_id from prompt_id
            payload["modelId"] = PROMPT_MODEL_MAP[params["prompt_id"]]
            logger.info(
                f"[Leonardo] Using model from prompt_id mapping: "
                f"{params['prompt_id']} -> {payload['modelId']}"
            )

        # Optional parameters
        if "guidance_scale" in params:
            payload["guidance_scale"] = params["guidance_scale"]
        if "num_inference_steps" in params:
            payload["num_inference_steps"] = params["num_inference_steps"]
        if "seed" in params:
            payload["seed"] = params["seed"]
        if "preset_style" in params:
            payload["presetStyle"] = params["preset_style"]
        if "negative_prompt" in params:
            payload["negative_prompt"] = params["negative_prompt"]
        if "alchemy" in params:
            payload["alchemy"] = params["alchemy"]
        if "photo_real" in params:
            payload["photoReal"] = params["photo_real"]
        if "photo_real_version" in params:
            payload["photoRealVersion"] = params["photo_real_version"]

        logger.info(
            f"[Leonardo] Starting txt2img generation: "
            f"{width}x{height}, model={'modelId' in payload and 'custom' or payload.get('sd_version', 'default')}"
        )

        # Make generation request
        response = requests.post(
            f"{LEONARDO_BASE_URL}/generations",
            json=payload,
            headers=self._get_headers()
        )

        self._handle_response_error(response)
        result = response.json()

        generation_job = result.get("sdGenerationJob", {})
        generation_id = generation_job.get("generationId")

        if not generation_id:
            raise GenerationError("No generation ID returned from API")

        logger.info(f"[Leonardo] Generation created: {generation_id}")

        # Poll for result
        generation_data = self._poll_for_generation(generation_id, progress_callback)

        # Extract URLs from generated images
        generated_images = generation_data.get("generated_images", [])
        urls = [img.get("url") for img in generated_images if img.get("url")]

        logger.info(f"[Leonardo] Generation complete: {len(urls)} images")

        return GenerationResult(
            urls=urls,
            raw_response=generation_data,
            provider_task_id=generation_id
        )

    def img2img(
        self,
        source_image: str,
        prompt: str,
        params: Dict[str, Any],
        progress_callback: Optional[ProgressCallback] = None
    ) -> GenerationResult:
        """
        Generate images from an existing image using Leonardo AI.

        Args:
            source_image: Leonardo image ID (from a previous generation)
            prompt: Text description to guide the transformation
            params: Generation parameters:
                - init_strength: float (0.1-0.9) - how much to preserve original
                - Plus all txt2img parameters
            progress_callback: Optional callback for progress updates

        Returns:
            GenerationResult with image URLs
        """
        # Build request payload (same as txt2img with init image)
        payload = {
            "prompt": prompt,
            "init_generation_image_id": source_image,
            "init_strength": params.get("init_strength", 0.5),
            "num_images": params.get("num_images", 4),
            "width": params.get("width", 1024),
            "height": params.get("height", 768),
        }

        # Model selection
        if "model_id" in params:
            payload["modelId"] = params["model_id"]
        elif "model" in params:
            payload["sd_version"] = params["model"]

        # Optional parameters
        if "guidance_scale" in params:
            payload["guidance_scale"] = params["guidance_scale"]
        if "num_inference_steps" in params:
            payload["num_inference_steps"] = params["num_inference_steps"]
        if "seed" in params:
            payload["seed"] = params["seed"]
        if "preset_style" in params:
            payload["presetStyle"] = params["preset_style"]
        if "negative_prompt" in params:
            payload["negative_prompt"] = params["negative_prompt"]

        logger.info(f"[Leonardo] Starting img2img generation from {source_image}")

        # Make generation request
        response = requests.post(
            f"{LEONARDO_BASE_URL}/generations",
            json=payload,
            headers=self._get_headers()
        )

        self._handle_response_error(response)
        result = response.json()

        generation_job = result.get("sdGenerationJob", {})
        generation_id = generation_job.get("generationId")

        if not generation_id:
            raise GenerationError("No generation ID returned from API")

        logger.info(f"[Leonardo] img2img generation created: {generation_id}")

        # Poll for result
        generation_data = self._poll_for_generation(generation_id, progress_callback)

        # Extract URLs from generated images
        generated_images = generation_data.get("generated_images", [])
        urls = [img.get("url") for img in generated_images if img.get("url")]

        logger.info(f"[Leonardo] img2img complete: {len(urls)} images")

        return GenerationResult(
            urls=urls,
            raw_response=generation_data,
            provider_task_id=generation_id
        )

    def _poll_for_video(
        self,
        generation_id: str,
        progress_callback: Optional[ProgressCallback] = None
    ) -> Dict[str, Any]:
        """
        Poll for video generation result until complete or timeout.

        Video generations use a different response structure than images.

        Args:
            generation_id: Leonardo video generation ID
            progress_callback: Optional callback for progress updates

        Returns:
            Complete video generation data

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
                progress_callback(elapsed_ms, f"Generating video... ({poll_count * POLL_INTERVAL_SECONDS}s)")

            # Make status request
            response = requests.get(
                f"{LEONARDO_BASE_URL}/generations/{generation_id}",
                headers=self._get_headers()
            )

            self._handle_response_error(response)
            result = response.json()

            generation = result.get("generations_by_pk", {})
            status = generation.get("status")

            if status == "COMPLETE":
                if progress_callback:
                    progress_callback(elapsed_ms, "Complete!")
                return generation
            elif status == "FAILED":
                raise GenerationError("Video generation failed")
            # else: PENDING, continue polling

            time.sleep(POLL_INTERVAL_SECONDS)
            poll_count += 1

        # Timeout
        raise TimeoutError(
            f"Video generation timed out after {MAX_POLL_TIMEOUT_SECONDS} seconds"
        )

    def img2vid(
        self,
        source_image: str,
        prompt: str,
        params: Dict[str, Any],
        progress_callback: Optional[ProgressCallback] = None
    ) -> GenerationResult:
        """
        Generate video from an image using Leonardo AI.

        Args:
            source_image: Leonardo image ID (from a previous generation or upload)
            prompt: Text description for video motion
            params: Video parameters:
                - image_type: str ("GENERATED" or "UPLOADED")
                - model: str (MOTION2, VEO3, etc.)
                - resolution: str (RESOLUTION_480, RESOLUTION_720, RESOLUTION_1080)
                - negative_prompt: str
                - seed: int
                - duration: int - video length in seconds
                - frame_interpolation: bool
            progress_callback: Optional callback for progress updates

        Returns:
            GenerationResult with video URLs
        """
        # Build request payload
        payload = {
            "imageId": source_image,
            "imageType": params.get("image_type", "GENERATED"),
            "prompt": prompt or "",
        }

        # Optional parameters
        if "model" in params:
            payload["model"] = params["model"]
        if "resolution" in params:
            payload["resolution"] = params["resolution"]
        if "negative_prompt" in params:
            payload["negativePrompt"] = params["negative_prompt"]
        if "seed" in params:
            payload["seed"] = params["seed"]
        if "duration" in params:
            payload["duration"] = params["duration"]
        if "frame_interpolation" in params:
            payload["frameInterpolation"] = params["frame_interpolation"]

        logger.info(f"[Leonardo] Starting img2vid generation from {source_image}")

        # Make video generation request
        response = requests.post(
            f"{LEONARDO_BASE_URL}/generations-image-to-video",
            json=payload,
            headers=self._get_headers()
        )

        self._handle_response_error(response)
        result = response.json()

        # Video generations return slightly different structure
        video_job = result.get("motionVideoGenerationJob", {})
        generation_id = video_job.get("generationId")

        if not generation_id:
            raise GenerationError("No generation ID returned from API")

        logger.info(f"[Leonardo] Video generation created: {generation_id}")

        # Poll for result
        generation_data = self._poll_for_video(generation_id, progress_callback)

        # Extract video URLs - Leonardo returns motion URLs in generated_images
        generated_images = generation_data.get("generated_images", [])
        urls = []
        for img in generated_images:
            # Video URL is in motionMP4URL field
            video_url = img.get("motionMP4URL")
            if video_url:
                urls.append(video_url)
            # Fallback to regular URL if no motion URL
            elif img.get("url"):
                urls.append(img.get("url"))

        logger.info(f"[Leonardo] Video generation complete: {len(urls)} videos")

        return GenerationResult(
            urls=urls,
            raw_response=generation_data,
            provider_task_id=generation_id
        )
