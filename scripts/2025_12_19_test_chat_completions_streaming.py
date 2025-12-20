"""
Test script to verify chat completions streaming returns usage with stream_options.

This tests the fix for the 0-token bug where chat completions API streaming
did not return usage data without stream_options={"include_usage": True}.

Usage:
    python scripts/2025_12_19_test_chat_completions_streaming.py
"""

import os
import sys
import base64
from pathlib import Path

# Add server to path
sys.path.insert(0, str(Path(__file__).parent.parent / "server"))

from openai import OpenAI


def encode_image(image_path: str) -> str:
    with open(image_path, "rb") as f:
        return base64.b64encode(f.read()).decode('utf-8')


def test_without_stream_options():
    """Test streaming WITHOUT stream_options - should get 0 usage."""
    print("=" * 80)
    print("TEST 1: Chat Completions Streaming WITHOUT stream_options")
    print("=" * 80)

    api_key = os.getenv('OPENAI_API_KEY')
    if not api_key:
        key_file = r"D:\openai\OPENAI_API_KEY.txt"
        if os.path.exists(key_file):
            with open(key_file, 'r') as f:
                api_key = f.read().strip()

    client = OpenAI(api_key=api_key)

    messages = [
        {"role": "system", "content": "You are a helpful assistant."},
        {"role": "user", "content": "What is 2+2? Answer briefly."}
    ]

    print("Making streaming call WITHOUT stream_options...")
    stream = client.chat.completions.create(
        model="gpt-4o-mini",
        messages=messages,
        stream=True
        # No stream_options!
    )

    usage_found = None
    content_chunks = []
    for chunk in stream:
        if hasattr(chunk, 'usage') and chunk.usage:
            usage_found = chunk.usage
            print(f"Found usage in chunk: {usage_found}")
        if chunk.choices and chunk.choices[0].delta.content:
            content_chunks.append(chunk.choices[0].delta.content)

    print(f"Content: {''.join(content_chunks)}")
    print(f"Usage found: {usage_found}")
    if not usage_found:
        print("EXPECTED: No usage data without stream_options")
    print()


def test_with_stream_options():
    """Test streaming WITH stream_options - should get usage."""
    print("=" * 80)
    print("TEST 2: Chat Completions Streaming WITH stream_options")
    print("=" * 80)

    api_key = os.getenv('OPENAI_API_KEY')
    if not api_key:
        key_file = r"D:\openai\OPENAI_API_KEY.txt"
        if os.path.exists(key_file):
            with open(key_file, 'r') as f:
                api_key = f.read().strip()

    client = OpenAI(api_key=api_key)

    messages = [
        {"role": "system", "content": "You are a helpful assistant."},
        {"role": "user", "content": "What is 2+2? Answer briefly."}
    ]

    print("Making streaming call WITH stream_options={'include_usage': True}...")
    stream = client.chat.completions.create(
        model="gpt-4o-mini",
        messages=messages,
        stream=True,
        stream_options={"include_usage": True}  # THE FIX!
    )

    usage_found = None
    content_chunks = []
    for chunk in stream:
        if hasattr(chunk, 'usage') and chunk.usage:
            usage_found = chunk.usage
            print(f"Found usage in chunk: {usage_found}")
        if chunk.choices and chunk.choices[0].delta.content:
            content_chunks.append(chunk.choices[0].delta.content)

    print(f"Content: {''.join(content_chunks)}")
    print(f"Usage found: {usage_found}")
    if usage_found:
        print(f"  prompt_tokens: {usage_found.prompt_tokens}")
        print(f"  completion_tokens: {usage_found.completion_tokens}")
        print(f"  total_tokens: {usage_found.total_tokens}")
        print("SUCCESS: Usage data returned with stream_options!")
    else:
        print("ERROR: No usage data even with stream_options!")
    print()


def test_vision_with_stream_options():
    """Test vision streaming WITH stream_options."""
    print("=" * 80)
    print("TEST 3: Vision + Chat Completions Streaming WITH stream_options")
    print("=" * 80)

    image_path = r"D:\OMS\2025-12-21\oms3\therestlesscat_Art_style_Anime_base_grounded_real-world_cinem_ad5aa47c-b9f5-4733-9a7a-9ee5301e6018_2.png"

    if not os.path.exists(image_path):
        print(f"Image not found: {image_path}")
        return

    api_key = os.getenv('OPENAI_API_KEY')
    if not api_key:
        key_file = r"D:\openai\OPENAI_API_KEY.txt"
        if os.path.exists(key_file):
            with open(key_file, 'r') as f:
                api_key = f.read().strip()

    client = OpenAI(api_key=api_key)

    print("Encoding image...")
    image_base64 = encode_image(image_path)

    messages = [
        {"role": "system", "content": "You are a visual analyst. Be brief."},
        {
            "role": "user",
            "content": [
                {
                    "type": "image_url",
                    "image_url": {
                        "url": f"data:image/png;base64,{image_base64}",
                        "detail": "auto"
                    }
                }
            ]
        },
        {"role": "user", "content": "Describe this image in one sentence."}
    ]

    print("Making vision streaming call WITH stream_options...")
    stream = client.chat.completions.create(
        model="gpt-4o-mini",  # Vision-capable model
        messages=messages,
        stream=True,
        stream_options={"include_usage": True}
    )

    usage_found = None
    content_chunks = []
    for chunk in stream:
        if hasattr(chunk, 'usage') and chunk.usage:
            usage_found = chunk.usage
            print(f"Found usage in chunk!")
        if chunk.choices and chunk.choices[0].delta.content:
            content_chunks.append(chunk.choices[0].delta.content)

    print(f"Content: {''.join(content_chunks)}")
    if usage_found:
        print(f"Usage:")
        print(f"  prompt_tokens: {usage_found.prompt_tokens}")
        print(f"  completion_tokens: {usage_found.completion_tokens}")
        print(f"  total_tokens: {usage_found.total_tokens}")
        print("SUCCESS: Vision streaming with usage data!")
    else:
        print("ERROR: No usage data for vision streaming!")


if __name__ == "__main__":
    test_without_stream_options()
    test_with_stream_options()
    test_vision_with_stream_options()
