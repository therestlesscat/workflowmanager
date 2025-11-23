"""
Extended tests for DisplayFormatter - color/ANSI and image encoding methods.

Tests:
- hex_to_ansi_swatch()
- strip_ansi_codes()
- pad_with_ansi()
- encode_image_to_base64()
"""

import unittest
import os
import sys
import tempfile
from unittest.mock import Mock

# Add parent directory to path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from core.display_formatter import DisplayFormatter


class TestDisplayFormatterColorMethods(unittest.TestCase):
    """Test color and ANSI code handling methods."""

    def setUp(self):
        """Set up test fixtures."""
        self.mock_logger = Mock()
        self.formatter = DisplayFormatter(self.mock_logger)

    def test_hex_to_ansi_swatch_valid_color(self):
        """Test converting valid HEX color to ANSI swatch."""
        # Test with # prefix
        swatch = self.formatter.hex_to_ansi_swatch('#FF0000')
        self.assertIn('\033[48;2;255;0;0m', swatch)  # Red background
        self.assertIn('\033[0m', swatch)  # Reset code

        # Test without # prefix
        swatch = self.formatter.hex_to_ansi_swatch('00FF00')
        self.assertIn('\033[48;2;0;255;0m', swatch)  # Green background
        self.assertIn('\033[0m', swatch)  # Reset code

    def test_hex_to_ansi_swatch_invalid_color(self):
        """Test handling of invalid HEX color."""
        # Invalid color should return empty spaces
        swatch = self.formatter.hex_to_ansi_swatch('INVALID')
        self.assertEqual(swatch, '  ')

    def test_hex_to_ansi_swatch_edge_cases(self):
        """Test edge cases for hex color conversion."""
        # Black
        swatch = self.formatter.hex_to_ansi_swatch('#000000')
        self.assertIn('\033[48;2;0;0;0m', swatch)

        # White
        swatch = self.formatter.hex_to_ansi_swatch('#FFFFFF')
        self.assertIn('\033[48;2;255;255;255m', swatch)

        # Gray
        swatch = self.formatter.hex_to_ansi_swatch('#808080')
        self.assertIn('\033[48;2;128;128;128m', swatch)

    def test_strip_ansi_codes_with_codes(self):
        """Test stripping ANSI codes from string."""
        # String with ANSI color codes
        text_with_ansi = '\033[48;2;255;0;0mRed Text\033[0m'
        stripped = self.formatter.strip_ansi_codes(text_with_ansi)
        self.assertEqual(stripped, 'Red Text')

        # String with multiple ANSI codes
        complex_text = '\033[1m\033[31mBold Red\033[0m Normal'
        stripped = self.formatter.strip_ansi_codes(complex_text)
        self.assertEqual(stripped, 'Bold Red Normal')

    def test_strip_ansi_codes_without_codes(self):
        """Test stripping on plain text."""
        plain_text = 'Plain Text'
        stripped = self.formatter.strip_ansi_codes(plain_text)
        self.assertEqual(stripped, plain_text)

    def test_pad_with_ansi_no_codes(self):
        """Test padding plain text."""
        text = 'Hello'
        padded = self.formatter.pad_with_ansi(text, 10)
        self.assertEqual(len(padded), 10)
        self.assertTrue(padded.startswith('Hello'))
        self.assertTrue(padded.endswith(' ' * 5))

    def test_pad_with_ansi_with_codes(self):
        """Test padding text containing ANSI codes."""
        # Text with ANSI codes - visual length is 5
        text_with_ansi = '\033[48;2;255;0;0mHello\033[0m'
        padded = self.formatter.pad_with_ansi(text_with_ansi, 10)

        # Visual length should be 10
        visual_length = len(self.formatter.strip_ansi_codes(padded))
        self.assertEqual(visual_length, 10)

        # Should still contain ANSI codes
        self.assertIn('\033[48;2;255;0;0m', padded)
        self.assertIn('\033[0m', padded)

    def test_pad_with_ansi_exact_width(self):
        """Test padding when text is already at desired width."""
        text = 'Exact'
        padded = self.formatter.pad_with_ansi(text, 5)
        self.assertEqual(padded, text)

    def test_pad_with_ansi_too_long(self):
        """Test padding when text exceeds desired width."""
        text = 'TooLongText'
        padded = self.formatter.pad_with_ansi(text, 5)
        # Should not add padding when text is already too long
        self.assertEqual(padded, text)


class TestDisplayFormatterImageEncoding(unittest.TestCase):
    """Test image encoding methods."""

    def setUp(self):
        """Set up test fixtures."""
        self.mock_logger = Mock()
        self.formatter = DisplayFormatter(self.mock_logger)

    def test_encode_image_png(self):
        """Test encoding PNG image."""
        # Create temporary PNG file
        with tempfile.NamedTemporaryFile(mode='wb', delete=False, suffix='.png') as f:
            # Write minimal PNG header
            f.write(b'\x89PNG\r\n\x1a\n')
            temp_file = f.name

        try:
            # Encode image
            base64_str, image_format = self.formatter.encode_image_to_base64(temp_file)

            # Verify output
            self.assertIsInstance(base64_str, str)
            self.assertTrue(len(base64_str) > 0)
            self.assertEqual(image_format, 'png')

        finally:
            # Clean up
            if os.path.exists(temp_file):
                os.unlink(temp_file)

    def test_encode_image_jpeg(self):
        """Test encoding JPEG image."""
        # Create temporary JPEG file
        with tempfile.NamedTemporaryFile(mode='wb', delete=False, suffix='.jpg') as f:
            # Write minimal JPEG header
            f.write(b'\xFF\xD8\xFF')
            temp_file = f.name

        try:
            # Encode image
            base64_str, image_format = self.formatter.encode_image_to_base64(temp_file)

            # Verify output
            self.assertIsInstance(base64_str, str)
            self.assertTrue(len(base64_str) > 0)
            self.assertEqual(image_format, 'jpeg')

        finally:
            # Clean up
            if os.path.exists(temp_file):
                os.unlink(temp_file)

    def test_encode_image_unknown_extension(self):
        """Test encoding image with unknown extension defaults to jpeg."""
        # Create temporary file with unknown extension
        with tempfile.NamedTemporaryFile(mode='wb', delete=False, suffix='.xyz') as f:
            f.write(b'dummy data')
            temp_file = f.name

        try:
            # Encode image
            base64_str, image_format = self.formatter.encode_image_to_base64(temp_file)

            # Should default to jpeg
            self.assertEqual(image_format, 'jpeg')

        finally:
            # Clean up
            if os.path.exists(temp_file):
                os.unlink(temp_file)

    def test_encode_image_file_not_found(self):
        """Test error handling when image file doesn't exist."""
        with self.assertRaises(FileNotFoundError):
            self.formatter.encode_image_to_base64('/nonexistent/image.png')

    def test_encode_image_various_formats(self):
        """Test format detection for various image extensions."""
        formats = {
            '.png': 'png',
            '.jpg': 'jpeg',
            '.jpeg': 'jpeg',
            '.gif': 'gif',
            '.bmp': 'bmp',
            '.webp': 'webp'
        }

        for ext, expected_format in formats.items():
            with tempfile.NamedTemporaryFile(mode='wb', delete=False, suffix=ext) as f:
                f.write(b'dummy data')
                temp_file = f.name

            try:
                _, image_format = self.formatter.encode_image_to_base64(temp_file)
                self.assertEqual(image_format, expected_format, f"Failed for extension {ext}")
            finally:
                if os.path.exists(temp_file):
                    os.unlink(temp_file)


if __name__ == '__main__':
    unittest.main()
