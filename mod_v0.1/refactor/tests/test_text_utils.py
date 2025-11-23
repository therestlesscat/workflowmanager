"""
Unit tests for text utility functions.

Tests:
- sanitize_text()
- truncate_text()
- normalize_whitespace()
- count_words()
- extract_first_n_chars()
"""

import unittest
import os
import sys

# Add parent directory to path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from utils.text_utils import (
    sanitize_text,
    truncate_text,
    normalize_whitespace,
    count_words,
    extract_first_n_chars
)


class TestSanitizeText(unittest.TestCase):
    """Test sanitize_text function."""

    def test_sanitize_unicode_spaces(self):
        """Test replacing Unicode spaces with ASCII spaces."""
        text = 'Hello\u2000World\u202FTest'  # Unicode spaces
        sanitized = sanitize_text(text)
        self.assertEqual(sanitized, 'Hello World Test')

    def test_sanitize_smart_quotes(self):
        """Test converting smart quotes to ASCII."""
        text = '\u2018single\u2019 \u201Cdouble\u201D'  # Smart quotes
        sanitized = sanitize_text(text)
        self.assertEqual(sanitized, "'single' \"double\"")

    def test_sanitize_dashes(self):
        """Test converting Unicode dashes to ASCII."""
        text = 'em\u2014dash en\u2013dash'  # Em and en dashes
        sanitized = sanitize_text(text)
        self.assertEqual(sanitized, 'em-dash en-dash')

    def test_sanitize_ellipsis(self):
        """Test converting Unicode ellipsis to ASCII."""
        text = 'Hello\u2026'  # Unicode ellipsis
        sanitized = sanitize_text(text)
        self.assertEqual(sanitized, 'Hello...')

    def test_sanitize_multiple_newlines(self):
        """Test collapsing 3+ newlines to 2."""
        text = 'Line1\n\n\n\n\nLine2'
        sanitized = sanitize_text(text)
        self.assertEqual(sanitized, 'Line1\n\nLine2')

    def test_sanitize_trailing_whitespace(self):
        """Test trimming trailing whitespace from lines."""
        text = 'Line1  \nLine2\t\nLine3   '
        sanitized = sanitize_text(text)
        self.assertEqual(sanitized, 'Line1\nLine2\nLine3')

    def test_sanitize_empty_text(self):
        """Test sanitizing empty text."""
        self.assertEqual(sanitize_text(''), '')
        self.assertEqual(sanitize_text(None), None)

    def test_sanitize_plain_text(self):
        """Test sanitizing plain ASCII text (should be unchanged)."""
        text = 'Plain ASCII text with no special characters.'
        sanitized = sanitize_text(text)
        self.assertEqual(sanitized, text)


class TestTruncateText(unittest.TestCase):
    """Test truncate_text function."""

    def test_truncate_long_text(self):
        """Test truncating text longer than max length."""
        text = 'This is a very long text that needs truncation'
        truncated = truncate_text(text, 20)
        self.assertEqual(len(truncated), 20)
        self.assertTrue(truncated.endswith('...'))

    def test_truncate_short_text(self):
        """Test truncating text shorter than max length (no truncation)."""
        text = 'Short text'
        truncated = truncate_text(text, 20)
        self.assertEqual(truncated, text)

    def test_truncate_exact_length(self):
        """Test truncating text at exact max length."""
        text = 'Exact'
        truncated = truncate_text(text, 5)
        self.assertEqual(truncated, text)

    def test_truncate_custom_suffix(self):
        """Test truncating with custom suffix."""
        text = 'Long text that needs truncation'
        truncated = truncate_text(text, 15, suffix=' [...]')
        self.assertEqual(len(truncated), 15)
        self.assertTrue(truncated.endswith(' [...]'))


class TestNormalizeWhitespace(unittest.TestCase):
    """Test normalize_whitespace function."""

    def test_normalize_multiple_spaces(self):
        """Test collapsing multiple spaces to single space."""
        text = 'Hello    World     Test'
        normalized = normalize_whitespace(text)
        self.assertEqual(normalized, 'Hello World Test')

    def test_normalize_tabs_and_newlines(self):
        """Test converting tabs and newlines to spaces."""
        text = 'Hello\tWorld\nTest'
        normalized = normalize_whitespace(text)
        self.assertEqual(normalized, 'Hello World Test')

    def test_normalize_leading_trailing(self):
        """Test removing leading and trailing whitespace."""
        text = '   Hello World   '
        normalized = normalize_whitespace(text)
        self.assertEqual(normalized, 'Hello World')

    def test_normalize_empty_text(self):
        """Test normalizing empty text."""
        self.assertEqual(normalize_whitespace(''), '')
        self.assertEqual(normalize_whitespace(None), None)

    def test_normalize_mixed_whitespace(self):
        """Test normalizing mixed whitespace characters."""
        text = '  \t\n  Hello  \t  World  \n  '
        normalized = normalize_whitespace(text)
        self.assertEqual(normalized, 'Hello World')


class TestCountWords(unittest.TestCase):
    """Test count_words function."""

    def test_count_simple_text(self):
        """Test counting words in simple text."""
        text = 'Hello World Test'
        self.assertEqual(count_words(text), 3)

    def test_count_with_punctuation(self):
        """Test counting words with punctuation."""
        text = 'Hello, World! How are you?'
        # count_words splits on whitespace, so punctuation is part of words
        self.assertEqual(count_words(text), 5)

    def test_count_empty_text(self):
        """Test counting words in empty text."""
        self.assertEqual(count_words(''), 0)
        self.assertEqual(count_words(None), 0)

    def test_count_multiple_spaces(self):
        """Test counting words with multiple spaces."""
        text = 'Hello    World     Test'
        self.assertEqual(count_words(text), 3)

    def test_count_single_word(self):
        """Test counting single word."""
        text = 'Hello'
        self.assertEqual(count_words(text), 1)


class TestExtractFirstNChars(unittest.TestCase):
    """Test extract_first_n_chars function."""

    def test_extract_from_long_text(self):
        """Test extracting from text longer than n."""
        text = 'This is a long text for testing'
        extracted = extract_first_n_chars(text, 10)
        self.assertEqual(len(extracted), 13)  # 10 + 3 for '...'
        self.assertEqual(extracted, 'This is a ...')

    def test_extract_from_short_text(self):
        """Test extracting from text shorter than n."""
        text = 'Short'
        extracted = extract_first_n_chars(text, 10)
        self.assertEqual(extracted, text)

    def test_extract_no_ellipsis(self):
        """Test extracting without adding ellipsis."""
        text = 'This is a long text for testing'
        extracted = extract_first_n_chars(text, 10, add_ellipsis=False)
        self.assertEqual(len(extracted), 10)
        self.assertEqual(extracted, 'This is a ')

    def test_extract_exact_length(self):
        """Test extracting at exact text length."""
        text = 'Exact'
        extracted = extract_first_n_chars(text, 5)
        self.assertEqual(extracted, text)


if __name__ == '__main__':
    unittest.main()
