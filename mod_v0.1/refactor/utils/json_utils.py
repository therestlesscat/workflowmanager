"""
JSON parsing and manipulation utilities.

Copied from workflow_processor.py:2300-2355
"""

import json
import re
from typing import Any


# Copied from workflow_processor.py:2300-2355
def parse_json_response(content_str: str) -> Any:
    """
    Parse JSON from API response, handling markdown code blocks.

    Args:
        content_str: Raw response string from API

    Returns:
        Parsed JSON object

    Raises:
        json.JSONDecodeError: If JSON parsing fails
    """
    # First try to parse directly
    try:
        return json.loads(content_str)
    except json.JSONDecodeError:
        pass

    # Try to extract JSON from markdown code blocks
    # Pattern 1: ```json ... ```
    json_match = re.search(r'```json\s*(.*?)\s*```', content_str, re.DOTALL)
    if json_match:
        json_str = json_match.group(1)
        try:
            return json.loads(json_str)
        except json.JSONDecodeError:
            pass

    # Pattern 2: ``` ... ```
    code_match = re.search(r'```\s*(.*?)\s*```', content_str, re.DOTALL)
    if code_match:
        json_str = code_match.group(1)
        try:
            return json.loads(json_str)
        except json.JSONDecodeError:
            pass

    # Pattern 3: { ... } (find first complete JSON object)
    brace_start = content_str.find('{')
    if brace_start != -1:
        # Find matching closing brace
        brace_count = 0
        for i in range(brace_start, len(content_str)):
            if content_str[i] == '{':
                brace_count += 1
            elif content_str[i] == '}':
                brace_count -= 1
                if brace_count == 0:
                    json_str = content_str[brace_start:i+1]
                    try:
                        return json.loads(json_str)
                    except json.JSONDecodeError:
                        pass
                    break

    # If all parsing attempts fail, raise the original error
    raise json.JSONDecodeError(
        f"Could not parse JSON from response. Content:\n{content_str[:500]}",
        content_str,
        0
    )


def encode_image_to_base64(image_path: str) -> tuple:
    """
    Encode an image file to base64.

    Args:
        image_path: Path to the image file

    Returns:
        Tuple of (base64_string, image_format)
    """
    import base64
    from PIL import Image

    # Open and convert image
    with Image.open(image_path) as img:
        # Determine format
        image_format = img.format.lower()
        if image_format == 'jpeg':
            image_format = 'jpg'

        # Convert to bytes
        import io
        buffered = io.BytesIO()
        img.save(buffered, format=img.format)
        img_bytes = buffered.getvalue()

        # Encode to base64
        base64_str = base64.b64encode(img_bytes).decode('utf-8')

        return base64_str, image_format
