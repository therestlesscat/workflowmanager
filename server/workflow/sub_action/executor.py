"""
Sub-Action Executor - Execute media generation sub-actions with SSE streaming.

This module provides the execution logic for sub-actions that are triggered
from within workflow interactions. Sub-actions run provider operations
(like image generation) and stream progress back to the client.
"""

import asyncio
import json
import logging
import concurrent.futures
from typing import Any, Dict, AsyncGenerator
from dataclasses import dataclass

from db import Database
from modules.media.registry import MediaProviderRegistry
from modules.media.base import (
    ProviderError,
    AuthenticationError,
    InsufficientCreditsError,
    RateLimitError,
    GenerationError,
    TimeoutError as ProviderTimeoutError,
)
from utils import uuid7_str

logger = logging.getLogger(__name__)


@dataclass
class SubActionRequest:
    """Request data for a sub-action execution."""
    interaction_id: str
    provider: str           # "midjourney", "leonardo"
    action_type: str        # "txt2img", "img2img", "img2vid"
    prompt_id: str          # Identifier for the prompt being processed
    params: Dict[str, Any]  # Generation parameters including 'prompt'
    source_data: Any        # Original prompt data from workflow


def sse_event(event_type: str, data: dict) -> Dict[str, str]:
    """Format an SSE event for the EventSourceResponse."""
    return {"event": event_type, "data": json.dumps(data)}


async def execute_sub_action_stream(
    workflow_run_id: str,
    request: SubActionRequest,
    db: Database
) -> AsyncGenerator[Dict[str, str], None]:
    """
    Execute a sub-action and stream progress via SSE.

    This async generator yields SSE events as the sub-action executes:
    - started: Sub-action execution began
    - progress: Progress update from provider polling
    - complete: Generation finished with results
    - error: Error occurred

    Args:
        workflow_run_id: The workflow run this sub-action belongs to
        request: Sub-action request data
        db: Database instance for storing results

    Yields:
        SSE event dicts with 'event' and 'data' keys
    """
    action_id = f"sa_{uuid7_str()[:16]}"

    logger.info(
        f"[SubAction] Starting {request.action_type} for "
        f"provider={request.provider}, prompt_id={request.prompt_id}"
    )

    yield sse_event("started", {"action_id": action_id})

    # Create metadata record in database
    metadata_id = db.content_repo.store_generation(
        workflow_run_id=workflow_run_id,
        interaction_id=request.interaction_id,
        provider=request.provider,
        prompt_id=request.prompt_id,
        operation=request.action_type,
        request_params=request.params,
        source_data=request.source_data,
    )

    try:
        # Get provider instance
        try:
            provider = MediaProviderRegistry.get(request.provider)
        except ValueError as e:
            raise GenerationError(str(e))

        # Get the method to call
        method = getattr(provider, request.action_type, None)
        if method is None:
            raise GenerationError(
                f"Provider {request.provider} does not support {request.action_type}"
            )

        # Create event loop and progress queue for bridging sync->async
        loop = asyncio.get_event_loop()
        progress_queue: asyncio.Queue = asyncio.Queue()

        def progress_callback(elapsed_ms: int, message: str):
            """Callback for provider progress updates - bridges sync to async."""
            loop.call_soon_threadsafe(
                progress_queue.put_nowait,
                {"elapsed_ms": elapsed_ms, "message": message}
            )

        # Run provider method in thread pool (providers use sync requests)
        executor = concurrent.futures.ThreadPoolExecutor(max_workers=1)

        # Prepare arguments based on action type
        prompt = request.params.get("prompt", "")
        params = {k: v for k, v in request.params.items() if k != "prompt"}

        if request.action_type == "txt2img":
            future = loop.run_in_executor(
                executor,
                lambda: method(prompt, params, progress_callback=progress_callback)
            )
        elif request.action_type == "img2img":
            source_image = request.params.get("source_image", "")
            future = loop.run_in_executor(
                executor,
                lambda: method(source_image, prompt, params, progress_callback=progress_callback)
            )
        elif request.action_type == "img2vid":
            source_image = request.params.get("source_image", "")
            future = loop.run_in_executor(
                executor,
                lambda: method(source_image, prompt, params, progress_callback=progress_callback)
            )
        else:
            raise GenerationError(f"Unknown action type: {request.action_type}")

        # Stream progress while waiting for completion
        while not future.done():
            try:
                # Check for progress with timeout
                progress = await asyncio.wait_for(progress_queue.get(), timeout=0.5)
                yield sse_event("progress", progress)
            except asyncio.TimeoutError:
                # No progress update, just continue waiting
                pass

        # Get the result (may raise exception)
        result = await future
        executor.shutdown(wait=False)

        # Update metadata with completion
        db.content_repo.update_generation_status(
            metadata_id=metadata_id,
            status="completed",
            response_data=result.raw_response,
            provider_task_id=result.provider_task_id,
        )

        # Store individual content items
        content_ids = []
        content_type = "video" if request.action_type == "img2vid" else "image"

        for index, url in enumerate(result.urls):
            content_id = db.content_repo.store_content(
                metadata_id=metadata_id,
                workflow_run_id=workflow_run_id,
                index=index,
                provider_url=url,
                content_type=content_type,
            )
            content_ids.append(content_id)

        logger.info(
            f"[SubAction] Complete: {len(result.urls)} {content_type}s generated, "
            f"metadata_id={metadata_id}"
        )

        yield sse_event("complete", {
            "urls": result.urls,
            "metadata_id": metadata_id,
            "content_ids": content_ids,
        })

    except AuthenticationError as e:
        logger.error(f"[SubAction] Auth error: {e}")
        db.content_repo.update_generation_status(
            metadata_id=metadata_id,
            status="failed",
            error_message=str(e),
        )
        yield sse_event("error", {"message": f"Authentication failed: {e.message}"})

    except InsufficientCreditsError as e:
        logger.error(f"[SubAction] Credits error: {e}")
        db.content_repo.update_generation_status(
            metadata_id=metadata_id,
            status="failed",
            error_message=str(e),
        )
        yield sse_event("error", {"message": f"Insufficient credits: {e.message}"})

    except RateLimitError as e:
        logger.error(f"[SubAction] Rate limit: {e}")
        db.content_repo.update_generation_status(
            metadata_id=metadata_id,
            status="failed",
            error_message=str(e),
        )
        yield sse_event("error", {
            "message": f"Rate limited: {e.message}",
            "retry_after": e.retry_after
        })

    except ProviderTimeoutError as e:
        logger.error(f"[SubAction] Timeout: {e}")
        db.content_repo.update_generation_status(
            metadata_id=metadata_id,
            status="failed",
            error_message=str(e),
        )
        yield sse_event("error", {"message": f"Generation timed out: {e.message}"})

    except GenerationError as e:
        logger.error(f"[SubAction] Generation error: {e}")
        db.content_repo.update_generation_status(
            metadata_id=metadata_id,
            status="failed",
            error_message=str(e),
        )
        yield sse_event("error", {"message": f"Generation failed: {e.message}"})

    except NotImplementedError as e:
        logger.error(f"[SubAction] Not implemented: {e}")
        db.content_repo.update_generation_status(
            metadata_id=metadata_id,
            status="failed",
            error_message=str(e),
        )
        yield sse_event("error", {"message": str(e)})

    except Exception as e:
        logger.exception(f"[SubAction] Unexpected error: {e}")
        db.content_repo.update_generation_status(
            metadata_id=metadata_id,
            status="failed",
            error_message=str(e),
        )
        yield sse_event("error", {"message": f"Unexpected error: {str(e)}"})
