"""
Shared utility functions for the API.
"""

import re
from datetime import datetime, date
from typing import Any


def sanitize_error_message(message: str, max_base64_len: int = 50) -> str:
    """Truncate base64 strings in error messages to prevent huge outputs."""
    # Pattern matches base64 data (long alphanumeric strings with +/= chars)
    # Only truncate if > 100 chars to avoid false positives
    pattern = r'(data:[^;]+;base64,)?([A-Za-z0-9+/=]{100,})'

    def truncate(match):
        prefix = match.group(1) or ''
        data = match.group(2)
        if len(data) > max_base64_len:
            return f"{prefix}[base64 data, {len(data)} chars truncated]"
        return match.group(0)

    return re.sub(pattern, truncate, message)


def make_json_serializable(data: Any) -> Any:
    """
    Recursively convert non-JSON-serializable types to serializable equivalents.

    Handles:
    - datetime/date -> ISO format string
    - MongoDB ObjectId -> string
    - bytes -> base64 string (truncated if large)
    - Other non-serializable -> string representation

    Args:
        data: Any data structure (dict, list, or primitive)

    Returns:
        JSON-serializable version of the data
    """
    if data is None:
        return None

    if isinstance(data, dict):
        return {key: make_json_serializable(value) for key, value in data.items()}

    if isinstance(data, list):
        return [make_json_serializable(item) for item in data]

    if isinstance(data, (datetime, date)):
        return data.isoformat()

    if isinstance(data, bytes):
        # Convert bytes to base64, truncate if too large
        import base64
        encoded = base64.b64encode(data).decode('ascii')
        if len(encoded) > 100:
            return f"[bytes, {len(data)} bytes]"
        return encoded

    # Check for MongoDB ObjectId (avoid importing bson if not needed)
    type_name = type(data).__name__
    if type_name == 'ObjectId':
        return str(data)

    # Primitives that are already JSON-serializable
    if isinstance(data, (str, int, float, bool)):
        return data

    # Fallback for any other type - convert to string
    return str(data)
