"""
Text utility functions for workflow processing.

Provides text sanitization and formatting utilities.
"""

import re
from typing import Optional


def sanitize_text(text: str, preserve_emojis: bool = True) -> str:
    """
    Sanitize text for UTF-8 export by replacing problematic characters.

    Args:
        text: Input text string
        preserve_emojis: If True, preserve emoji characters (default: True)

    Returns:
        Sanitized text string
    """
    if not text:
        return text

    # Replace Unicode spaces with ASCII spaces
    text = re.sub(r'[\u2000-\u200B\u202F\u205F]', ' ', text)

    # Convert smart quotes to ASCII
    text = text.replace('\u2018', "'")  # Left single quote
    text = text.replace('\u2019', "'")  # Right single quote
    text = text.replace('\u201C', '"')  # Left double quote
    text = text.replace('\u201D', '"')  # Right double quote

    # Convert dashes to ASCII
    text = text.replace('\u2013', '-')  # En dash
    text = text.replace('\u2014', '-')  # Em dash

    # Replace Unicode symbols
    text = text.replace('\u2026', '...')  # Ellipsis

    # Collapse 3+ newlines to 2
    text = re.sub(r'\n{3,}', '\n\n', text)

    # Trim line ends
    lines = text.split('\n')
    lines = [line.rstrip() for line in lines]
    text = '\n'.join(lines)

    return text


def truncate_text(text: str, max_length: int, suffix: str = '...') -> str:
    """
    Truncate text to a maximum length, adding suffix if truncated.

    Args:
        text: Input text
        max_length: Maximum length (including suffix)
        suffix: Suffix to add if truncated (default: '...')

    Returns:
        Truncated text
    """
    if len(text) <= max_length:
        return text

    return text[:max_length - len(suffix)] + suffix


def normalize_whitespace(text: str) -> str:
    """
    Normalize whitespace in text.

    - Converts all whitespace to single spaces
    - Removes leading/trailing whitespace
    - Collapses multiple spaces to single space

    Args:
        text: Input text

    Returns:
        Normalized text
    """
    if not text:
        return text

    # Replace all whitespace with single spaces
    text = re.sub(r'\s+', ' ', text)

    # Strip leading/trailing whitespace
    text = text.strip()

    return text


def count_words(text: str) -> int:
    """
    Count words in text.

    Args:
        text: Input text

    Returns:
        Word count
    """
    if not text:
        return 0

    # Split on whitespace and count non-empty strings
    words = text.split()
    return len(words)


def extract_first_n_chars(text: str, n: int, add_ellipsis: bool = True) -> str:
    """
    Extract first n characters from text.

    Args:
        text: Input text
        n: Number of characters to extract
        add_ellipsis: Add '...' if text is truncated

    Returns:
        Extracted text
    """
    if len(text) <= n:
        return text

    result = text[:n]
    if add_ellipsis:
        result += '...'

    return result
