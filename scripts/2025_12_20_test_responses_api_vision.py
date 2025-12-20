"""
Test script to verify if OpenAI Responses API supports vision/image input.

Usage:
    python scripts/2025_12_20_test_responses_api_vision.py [model]

Examples:
    python scripts/2025_12_20_test_responses_api_vision.py gpt-5.1
    python scripts/2025_12_20_test_responses_api_vision.py gpt-5.2
"""

import os
import sys
import base64
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / "server"))

from openai import OpenAI


def encode_image(image_path: str) -> str:
    with open(image_path, "rb") as f:
        return base64.b64encode(f.read()).decode('utf-8')


def test_responses_api_vision(model: str = "gpt-5.1"):
    """Test if Responses API supports vision."""
    print("=" * 80)
    print(f"Testing Responses API with Vision ({model})")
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
    print(f"Image encoded: {len(image_base64)} chars")

    # Responses API format with input_image
    messages = [
        {
            "role": "developer",
            "content": [{"type": "input_text", "text": "You are a visual analyst. Be brief."}]
        },
        {
            "role": "user",
            "content": [
                {
                    "type": "input_image",
                    "image_url": f"data:image/png;base64,{image_base64}"
                }
            ]
        },
        {
            "role": "user",
            "content": [{"type": "input_text", "text": "Describe this image in one sentence."}]
        }
    ]

    print(f"\nCalling client.responses.create() with vision (model={model})...")
    try:
        response = client.responses.create(
            model=model,
            input=messages,
            stream=False
        )

        print("\nSUCCESS! Responses API supports vision.")
        print(f"Response type: {type(response)}")

        # Extract content
        if hasattr(response, 'output') and response.output:
            last_msg = response.output[-1] if isinstance(response.output, list) else response.output
            if hasattr(last_msg, 'content'):
                for item in last_msg.content:
                    if hasattr(item, 'text'):
                        print(f"Content: {item.text}")

        # Show usage
        if hasattr(response, 'usage'):
            print(f"\nUsage:")
            print(f"  input_tokens: {response.usage.input_tokens}")
            print(f"  output_tokens: {response.usage.output_tokens}")
            print(f"  total_tokens: {response.usage.total_tokens}")

    except Exception as e:
        print(f"\nERROR: {type(e).__name__}: {e}")
        print("\nResponses API may NOT support vision for this model.")


if __name__ == "__main__":
    model = sys.argv[1] if len(sys.argv) > 1 else "gpt-5.1"
    test_responses_api_vision(model)
