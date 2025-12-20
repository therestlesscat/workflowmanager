"""
Test script to debug vision streaming token extraction.
Makes a direct streaming API call with vision to see what events are returned.

Usage:
    python scripts/2025_12_19_test_vision_streaming_tokens.py
"""

import os
import sys
import base64
import json
from pathlib import Path

# Add server to path
sys.path.insert(0, str(Path(__file__).parent.parent / "server"))

from openai import OpenAI


def encode_image(image_path: str) -> str:
    """Encode image to base64."""
    with open(image_path, "rb") as f:
        return base64.b64encode(f.read()).decode('utf-8')


def test_vision_streaming():
    """Test vision streaming and log all events."""

    # Configuration
    image_path = r"D:\OMS\2025-12-21\oms3\therestlesscat_Art_style_Anime_base_grounded_real-world_cinem_ad5aa47c-b9f5-4733-9a7a-9ee5301e6018_2.png"
    model = "gpt-5.1"

    if not os.path.exists(image_path):
        print(f"ERROR: Image not found: {image_path}")
        return

    print(f"Testing vision streaming with: {model}")
    print(f"Image: {image_path}")
    print("=" * 80)

    # Initialize client
    api_key = os.getenv('OPENAI_API_KEY')
    if not api_key:
        # Try loading from file
        key_file = r"D:\openai\OPENAI_API_KEY.txt"
        if os.path.exists(key_file):
            with open(key_file, 'r') as f:
                api_key = f.read().strip()
        else:
            print("ERROR: OPENAI_API_KEY not set and key file not found")
            return

    client = OpenAI(api_key=api_key)

    # Encode image
    print("Encoding image...")
    image_base64 = encode_image(image_path)
    print(f"Image encoded, length: {len(image_base64)} chars")

    # Build request - using responses API format (input_image instead of image_url)
    messages = [
        {
            "role": "developer",  # responses API uses 'developer' instead of 'system'
            "content": [{"type": "input_text", "text": "You are a visual analyst. Describe what you see briefly."}]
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
            "content": [{"type": "input_text", "text": "Describe this image. Respond with JSON: {\"description\": \"...\", \"mood\": \"...\"}"}]
        }
    ]

    print("\nMaking streaming API call...")
    print("=" * 80)

    # Track all events
    event_types = []
    content_chunks = []
    usage_data = None

    # Make streaming call using responses API (with JSON format like workflow)
    stream = client.responses.create(
        model=model,
        input=messages,
        text={"format": {"type": "json_object"}},  # Match workflow's response_format
        stream=True
    )

    print("\nStream events received:")
    print("-" * 80)

    for event in stream:
        event_type = getattr(event, 'type', 'unknown')
        event_types.append(event_type)

        # Log non-delta events
        if event_type not in ('response.output_text.delta', 'response.content_part.delta'):
            print(f"Event: {event_type}")

            # Check for usage in various places
            if hasattr(event, 'usage'):
                print(f"  -> Has 'usage' attribute: {event.usage}")
                usage_data = event.usage

            if hasattr(event, 'response'):
                print(f"  -> Has 'response' attribute")
                if hasattr(event.response, 'usage'):
                    print(f"     -> response.usage: {event.response.usage}")
                    usage_data = event.response.usage
                else:
                    print(f"     -> response has no 'usage' (attrs: {[a for a in dir(event.response) if not a.startswith('_')]})")

        # Extract content
        if event_type == 'response.output_text.delta':
            if hasattr(event, 'delta'):
                content_chunks.append(event.delta)

    print("-" * 80)
    print(f"\nTotal events: {len(event_types)}")
    print(f"Unique event types: {sorted(set(event_types))}")

    # Show content
    content = "".join(content_chunks)
    print(f"\nContent received ({len(content)} chars):")
    print(content[:500] + "..." if len(content) > 500 else content)

    # Show usage
    print("\n" + "=" * 80)
    print("USAGE DATA:")
    print("=" * 80)
    if usage_data:
        print(f"  input_tokens: {getattr(usage_data, 'input_tokens', 'N/A')}")
        print(f"  output_tokens: {getattr(usage_data, 'output_tokens', 'N/A')}")
        print(f"  total_tokens: {getattr(usage_data, 'total_tokens', 'N/A')}")
        if hasattr(usage_data, 'input_tokens_details'):
            details = usage_data.input_tokens_details
            print(f"  input_tokens_details.cached_tokens: {getattr(details, 'cached_tokens', 'N/A')}")
    else:
        print("  NO USAGE DATA FOUND!")
        print("  This confirms the bug - usage is not being returned in streaming events")

    print("\n" + "=" * 80)
    print("Now testing NON-streaming call for comparison...")
    print("=" * 80)

    # Make non-streaming call for comparison
    response = client.responses.create(
        model=model,
        input=messages,
        stream=False
    )

    print("\nNon-streaming response:")
    if hasattr(response, 'usage'):
        usage = response.usage
        print(f"  input_tokens: {getattr(usage, 'input_tokens', 'N/A')}")
        print(f"  output_tokens: {getattr(usage, 'output_tokens', 'N/A')}")
        print(f"  total_tokens: {getattr(usage, 'total_tokens', 'N/A')}")
        if hasattr(usage, 'input_tokens_details'):
            details = usage.input_tokens_details
            print(f"  input_tokens_details.cached_tokens: {getattr(details, 'cached_tokens', 'N/A')}")
    else:
        print("  NO USAGE DATA (unexpected!)")


def test_non_vision_streaming():
    """Test non-vision streaming for comparison."""
    print("\n" + "=" * 80)
    print("TESTING NON-VISION STREAMING (for comparison)")
    print("=" * 80)

    model = "gpt-5.1"

    api_key = os.getenv('OPENAI_API_KEY')
    if not api_key:
        key_file = r"D:\openai\OPENAI_API_KEY.txt"
        if os.path.exists(key_file):
            with open(key_file, 'r') as f:
                api_key = f.read().strip()

    client = OpenAI(api_key=api_key)

    # Simple text-only message
    messages = [
        {
            "role": "developer",
            "content": [{"type": "input_text", "text": "You are a helpful assistant."}]
        },
        {
            "role": "user",
            "content": [{"type": "input_text", "text": "What is 2+2? Answer in one word."}]
        }
    ]

    print("\nMaking NON-vision streaming API call...")
    event_types = []
    usage_data = None

    stream = client.responses.create(
        model=model,
        input=messages,
        stream=True
    )

    for event in stream:
        event_type = getattr(event, 'type', 'unknown')
        event_types.append(event_type)

        if event_type == 'response.completed':
            print(f"Event: {event_type}")
            if hasattr(event, 'response') and hasattr(event.response, 'usage'):
                usage_data = event.response.usage
                print(f"  -> response.usage: {usage_data}")

    print(f"\nUnique event types: {sorted(set(event_types))}")
    print("\nUSAGE DATA:")
    if usage_data:
        print(f"  input_tokens: {getattr(usage_data, 'input_tokens', 'N/A')}")
        print(f"  output_tokens: {getattr(usage_data, 'output_tokens', 'N/A')}")
    else:
        print("  NO USAGE DATA!")


if __name__ == "__main__":
    test_vision_streaming()
    test_non_vision_streaming()
