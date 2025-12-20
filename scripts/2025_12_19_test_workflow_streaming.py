"""
Test script that mimics the exact workflow streaming code path.
Uses _process_stream_with_cancellation to test threading behavior.

Usage:
    python scripts/2025_12_19_test_workflow_streaming.py
"""

import os
import sys
import base64
import threading
import time
from pathlib import Path
from typing import Optional, Dict, Callable, Generator, Tuple, List, Any

# Add server to path
sys.path.insert(0, str(Path(__file__).parent.parent / "server"))

from openai import OpenAI

CANCEL_CHECK_INTERVAL = 0.1


class MockLogger:
    """Mock logger for testing."""
    def info(self, msg): print(f"[INFO] {msg}")
    def debug(self, msg): print(f"[DEBUG] {msg}")
    def warning(self, msg): print(f"[WARN] {msg}")


class MockContext:
    """Mock context for testing."""
    def __init__(self):
        self.logger = MockLogger()


def _extract_stream_chunk_usage(chunk, api_endpoint: str, context=None) -> Optional[Dict]:
    """Extract usage info from a streaming chunk - EXACT copy from provider."""
    if api_endpoint == "responses":
        chunk_type = getattr(chunk, 'type', None)
        if context and hasattr(context, 'logger') and chunk_type:
            if chunk_type not in ('response.output_text.delta', 'response.content_part.delta'):
                context.logger.debug(f"[STREAM_DEBUG] chunk.type={chunk_type}")

        if hasattr(chunk, 'type') and chunk.type == 'response.completed':
            if hasattr(chunk, 'response') and hasattr(chunk.response, 'usage'):
                usage = chunk.response.usage
                result = {
                    "prompt_tokens": getattr(usage, 'input_tokens', 0),
                    "completion_tokens": getattr(usage, 'output_tokens', 0),
                    "total_tokens": getattr(usage, 'total_tokens', 0),
                    "cached_tokens": 0
                }
                if hasattr(usage, 'input_tokens_details'):
                    result["cached_tokens"] = getattr(usage.input_tokens_details, 'cached_tokens', 0)
                if context and hasattr(context, 'logger'):
                    context.logger.info(f"[STREAM_DEBUG] Extracted usage from response.completed: {result}")
                return result
            else:
                if context and hasattr(context, 'logger'):
                    has_response = hasattr(chunk, 'response')
                    has_usage = hasattr(chunk.response, 'usage') if has_response else False
                    context.logger.warning(f"[STREAM_DEBUG] response.completed but no usage! has_response={has_response}, has_usage={has_usage}")

        # Fallback checks
        if hasattr(chunk, 'type') and chunk.type == 'response.done':
            if hasattr(chunk, 'response') and hasattr(chunk.response, 'usage'):
                usage = chunk.response.usage
                result = {
                    "prompt_tokens": getattr(usage, 'input_tokens', 0),
                    "completion_tokens": getattr(usage, 'output_tokens', 0),
                    "total_tokens": getattr(usage, 'total_tokens', 0),
                    "cached_tokens": 0
                }
                if context:
                    context.logger.info(f"[STREAM_DEBUG] Extracted usage from response.done: {result}")
                return result

        if hasattr(chunk, 'usage') and chunk.usage:
            usage = chunk.usage
            result = {
                "prompt_tokens": getattr(usage, 'input_tokens', getattr(usage, 'prompt_tokens', 0)),
                "completion_tokens": getattr(usage, 'output_tokens', getattr(usage, 'completion_tokens', 0)),
                "total_tokens": getattr(usage, 'total_tokens', 0),
                "cached_tokens": 0
            }
            if context:
                context.logger.info(f"[STREAM_DEBUG] Extracted usage from chunk.usage: {result}")
            return result

    return None


def _extract_stream_chunk_content(chunk, api_endpoint: str) -> str:
    """Extract content from a streaming chunk."""
    if api_endpoint == "responses":
        if hasattr(chunk, 'type') and chunk.type == 'response.output_text.delta':
            if hasattr(chunk, 'delta'):
                return chunk.delta
    return ""


def _process_stream_with_cancellation(
    stream_iterator: Generator,
    cancel_event,
    context,
    extract_content: Callable[[Any], Optional[str]],
    extract_usage: Callable[[Any], Optional[Dict[str, int]]],
    progress_callback: Optional[Callable[[int, float], None]] = None,
    close_stream: Optional[Callable[[], None]] = None,
    provider_name: str = "API"
) -> Tuple[List[str], Dict[str, int], bool]:
    """EXACT copy of base.py _process_stream_with_cancellation"""
    start_time = time.time()
    content_chunks = []
    usage = {
        "prompt_tokens": 0,
        "completion_tokens": 0,
        "total_tokens": 0,
        "cached_tokens": 0
    }
    was_cancelled = False

    stream_iter = iter(stream_iterator)
    stream_done = False

    while not stream_done:
        if cancel_event and cancel_event.is_set():
            context.logger.info(f"[AI STREAMING] {provider_name} request cancelled by user")
            if close_stream:
                close_stream()
            was_cancelled = True
            break

        chunk_holder = [None]
        stop_iteration = [False]
        exception_holder = [None]

        def get_next_chunk():
            try:
                chunk_holder[0] = next(stream_iter)
            except StopIteration:
                stop_iteration[0] = True
            except Exception as e:
                exception_holder[0] = e

        chunk_thread = threading.Thread(target=get_next_chunk, daemon=True)
        chunk_thread.start()

        while chunk_thread.is_alive():
            chunk_thread.join(timeout=CANCEL_CHECK_INTERVAL)
            if cancel_event and cancel_event.is_set():
                context.logger.info(f"[AI STREAMING] {provider_name} request cancelled while waiting")
                if close_stream:
                    close_stream()
                was_cancelled = True
                break

        if was_cancelled:
            break

        if exception_holder[0]:
            raise exception_holder[0]
        if stop_iteration[0]:
            stream_done = True
            continue

        chunk = chunk_holder[0]

        # Debug logging
        chunk_type = getattr(chunk, 'type', None)
        if chunk_type and chunk_type not in ('response.output_text.delta', 'response.content_part.delta'):
            context.logger.debug(f"[STREAM_CHUNK] Processing chunk type: {chunk_type}")

        chunk_content = extract_content(chunk)
        if chunk_content:
            content_chunks.append(chunk_content)

        chunk_usage = extract_usage(chunk)
        if chunk_usage:
            usage.update(chunk_usage)
            context.logger.info(f"[STREAM_CHUNK] Usage extracted: {chunk_usage}")

        if progress_callback:
            elapsed = time.time() - start_time
            progress_callback(usage.get("completion_tokens", len(content_chunks)), elapsed)

    context.logger.info(f"[STREAM_DONE] Final usage: {usage}")
    return content_chunks, usage, was_cancelled


def encode_image(image_path: str) -> str:
    with open(image_path, "rb") as f:
        return base64.b64encode(f.read()).decode('utf-8')


def test_workflow_streaming():
    """Test with exact workflow code path."""

    image_path = r"D:\OMS\2025-12-21\oms3\therestlesscat_Art_style_Anime_base_grounded_real-world_cinem_ad5aa47c-b9f5-4733-9a7a-9ee5301e6018_2.png"
    model = "gpt-5.1"
    api_endpoint = "responses"

    if not os.path.exists(image_path):
        print(f"ERROR: Image not found: {image_path}")
        return

    print(f"Testing workflow streaming path with: {model}")
    print("=" * 80)

    # Load API key
    api_key = os.getenv('OPENAI_API_KEY')
    if not api_key:
        key_file = r"D:\openai\OPENAI_API_KEY.txt"
        if os.path.exists(key_file):
            with open(key_file, 'r') as f:
                api_key = f.read().strip()

    client = OpenAI(api_key=api_key)
    context = MockContext()

    # Encode image
    print("Encoding image...")
    image_base64 = encode_image(image_path)

    # Build request
    messages = [
        {
            "role": "developer",
            "content": [{"type": "input_text", "text": "You are a visual analyst."}]
        },
        {
            "role": "user",
            "content": [
                {
                    "type": "input_image",
                    "image_url": f"data:image/png;base64,{image_base64}",
                    "detail": "auto"
                }
            ]
        },
        {
            "role": "user",
            "content": [{"type": "input_text", "text": "Describe this image. Respond with JSON: {\"description\": \"...\"}"}]
        }
    ]

    print("\nMaking streaming API call with workflow code path...")
    print("=" * 80)

    # Make streaming call
    stream = client.responses.create(
        model=model,
        input=messages,
        text={"format": {"type": "json_object"}},
        stream=True
    )

    # Use exact workflow code path
    content_chunks, usage, was_cancelled = _process_stream_with_cancellation(
        stream_iterator=stream,
        cancel_event=None,  # No cancellation
        context=context,
        extract_content=lambda chunk: _extract_stream_chunk_content(chunk, api_endpoint),
        extract_usage=lambda chunk: _extract_stream_chunk_usage(chunk, api_endpoint, context),
        progress_callback=None,
        close_stream=lambda: stream.close() if hasattr(stream, 'close') else None,
        provider_name="OpenAI"
    )

    print("\n" + "=" * 80)
    print("FINAL RESULTS:")
    print("=" * 80)
    print(f"Content length: {len(''.join(content_chunks))} chars")
    print(f"Was cancelled: {was_cancelled}")
    print(f"Usage: {usage}")
    print()
    if usage.get('total_tokens', 0) == 0:
        print("!!! BUG REPRODUCED: Usage is 0 !!!")
    else:
        print("SUCCESS: Usage was captured correctly")


if __name__ == "__main__":
    test_workflow_streaming()
