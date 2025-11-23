"""
Unit tests for API provider classes.

Tests:
- get_provider_name() method
- Provider initialization
- API key loading from file and environment
"""

import unittest
import os
import sys
import tempfile
from unittest.mock import Mock, patch, MagicMock

# Add parent directory to path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from api.openai_provider import OpenAIProvider
from api.claude_provider import ClaudeProvider


class TestOpenAIProvider(unittest.TestCase):
    """Test OpenAI provider functionality."""

    def setUp(self):
        """Set up test fixtures."""
        self.mock_logger = Mock()

    @patch('api.openai_provider.OpenAI')
    @patch.dict('os.environ', {'OPENAI_API_KEY': 'test-key-123'})
    def test_get_provider_name_chat_completions(self, mock_openai_class):
        """Test get_provider_name returns correct name for chat completions."""
        # Mock OpenAI client
        mock_client = MagicMock()
        mock_openai_class.return_value = mock_client

        # Create provider with chat completions (default)
        provider = OpenAIProvider(
            model="gpt-4o",
            logger=self.mock_logger,
            config={'api_key_file': None, 'use_responses_api': False}
        )

        # Test get_provider_name
        provider_name = provider.get_provider_name()
        self.assertIn("OpenAI", provider_name)
        self.assertIn("Chat Completions", provider_name)

    @patch('api.openai_provider.OpenAI')
    @patch.dict('os.environ', {'OPENAI_API_KEY': 'test-key-123'})
    def test_get_provider_name_responses_api(self, mock_openai_class):
        """Test get_provider_name returns correct name for responses API."""
        # Mock OpenAI client
        mock_client = MagicMock()
        mock_openai_class.return_value = mock_client

        # Create provider with responses API
        provider = OpenAIProvider(
            model="gpt-4o",
            logger=self.mock_logger,
            config={'api_key_file': None, 'use_responses_api': True}
        )

        # Test get_provider_name
        provider_name = provider.get_provider_name()
        self.assertIn("OpenAI", provider_name)
        self.assertIn("Responses API", provider_name)

    @patch('api.openai_provider.OpenAI')
    def test_load_api_key_from_file(self, mock_openai_class):
        """Test loading API key from file."""
        # Create temporary API key file
        with tempfile.NamedTemporaryFile(mode='w', delete=False, suffix='.txt') as f:
            f.write('test-api-key-123')
            temp_file = f.name

        try:
            # Create provider with API key file
            config = {'api_key_file': temp_file}
            provider = OpenAIProvider(
                model="gpt-4o",
                logger=self.mock_logger,
                config=config
            )

            # Verify API key was loaded
            self.assertIsNotNone(provider.client)
            mock_openai_class.assert_called_once()

        finally:
            # Clean up temporary file
            if os.path.exists(temp_file):
                os.unlink(temp_file)

    @patch('api.openai_provider.OpenAI')
    @patch.dict(os.environ, {'OPENAI_API_KEY': 'env-api-key-456'})
    def test_load_api_key_from_env(self, mock_openai_class):
        """Test loading API key from environment variable."""
        # Create provider without API key file
        provider = OpenAIProvider(
            model="gpt-4o",
            logger=self.mock_logger,
            config={}
        )

        # Verify API key was loaded from environment
        self.assertIsNotNone(provider.client)
        mock_openai_class.assert_called_once()

    @patch('api.openai_provider.OpenAI')
    def test_load_api_key_missing_file(self, mock_openai_class):
        """Test error handling when API key file doesn't exist."""
        config = {'api_key_file': '/nonexistent/file.txt'}

        with self.assertRaises(FileNotFoundError):
            OpenAIProvider(
                model="gpt-4o",
                logger=self.mock_logger,
                config=config
            )

    @patch('api.openai_provider.OpenAI')
    @patch.dict(os.environ, {}, clear=True)
    def test_load_api_key_missing_env(self, mock_openai_class):
        """Test error handling when API key not in environment."""
        # Remove any OPENAI_API_KEY from environment
        if 'OPENAI_API_KEY' in os.environ:
            del os.environ['OPENAI_API_KEY']

        with self.assertRaises(ValueError) as context:
            OpenAIProvider(
                model="gpt-4o",
                logger=self.mock_logger,
                config={}
            )

        self.assertIn("API key not found", str(context.exception))


class TestClaudeProvider(unittest.TestCase):
    """Test Claude provider functionality."""

    def setUp(self):
        """Set up test fixtures."""
        self.mock_logger = Mock()

    @patch('api.claude_provider.anthropic.Anthropic')
    @patch.dict('os.environ', {'ANTHROPIC_API_KEY': 'sk-ant-test-key'})
    def test_get_provider_name(self, mock_anthropic_class):
        """Test get_provider_name returns correct name."""
        # Mock Anthropic client
        mock_client = MagicMock()
        mock_anthropic_class.return_value = mock_client

        # Create provider
        provider = ClaudeProvider(
            model="claude-3-5-sonnet-20241022",
            logger=self.mock_logger,
            config={'api_key_file': None}
        )

        # Test get_provider_name
        provider_name = provider.get_provider_name()
        self.assertIn("Claude", provider_name)
        self.assertIn("Anthropic", provider_name)

    @patch('api.claude_provider.anthropic.Anthropic')
    def test_load_api_key_from_file(self, mock_anthropic_class):
        """Test loading API key from file."""
        # Create temporary API key file
        with tempfile.NamedTemporaryFile(mode='w', delete=False, suffix='.txt') as f:
            f.write('sk-ant-test-key-123')
            temp_file = f.name

        try:
            # Create provider with API key file
            config = {'api_key_file': temp_file}
            provider = ClaudeProvider(
                model="claude-3-5-sonnet-20241022",
                logger=self.mock_logger,
                config=config
            )

            # Verify API key was loaded
            self.assertIsNotNone(provider.client)
            mock_anthropic_class.assert_called_once()

        finally:
            # Clean up temporary file
            if os.path.exists(temp_file):
                os.unlink(temp_file)

    @patch('api.claude_provider.anthropic.Anthropic')
    @patch.dict(os.environ, {'ANTHROPIC_API_KEY': 'sk-ant-env-key-456'})
    def test_load_api_key_from_env(self, mock_anthropic_class):
        """Test loading API key from environment variable."""
        # Create provider without API key file
        provider = ClaudeProvider(
            model="claude-3-5-sonnet-20241022",
            logger=self.mock_logger,
            config={}
        )

        # Verify API key was loaded from environment
        self.assertIsNotNone(provider.client)
        mock_anthropic_class.assert_called_once()


if __name__ == '__main__':
    unittest.main()
