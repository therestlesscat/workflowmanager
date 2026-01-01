"""
Shared utility functions for the API.
"""

import re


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
