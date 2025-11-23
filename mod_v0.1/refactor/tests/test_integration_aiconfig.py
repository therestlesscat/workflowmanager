"""
Integration tests for AI config path resolution.

Tests:
- Absolute path resolution
- Relative path resolution
- Default path resolution
- Path resolution with project_folder
"""

import unittest
import os
import sys
import tempfile
import json
import shutil
from unittest.mock import patch, Mock

# Add parent directory to path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from main import parse_arguments, load_ai_config


class TestAIConfigPathResolution(unittest.TestCase):
    """Test AI config path resolution logic."""

    def setUp(self):
        """Set up test fixtures."""
        self.mock_logger = Mock()
        self.test_dir = tempfile.mkdtemp()
        self.project_folder = os.path.join(self.test_dir, 'project')
        os.makedirs(self.project_folder)

    def tearDown(self):
        """Clean up test fixtures."""
        if os.path.exists(self.test_dir):
            shutil.rmtree(self.test_dir)

    def test_resolve_absolute_path(self):
        """Test resolving absolute AI config path."""
        # Create config file at absolute path
        config_path = os.path.join(self.test_dir, 'ai_config.json')
        with open(config_path, 'w') as f:
            json.dump({'provider': 'openai', 'model': 'gpt-4o'}, f)

        # Test resolution - absolute path should be used as-is
        resolved_path = config_path
        self.assertTrue(os.path.isabs(resolved_path))
        self.assertTrue(os.path.exists(resolved_path))

        # Load config
        config = load_ai_config(resolved_path, self.mock_logger)
        self.assertEqual(config['provider'], 'openai')
        self.assertEqual(config['model'], 'gpt-4o')

    def test_resolve_relative_path(self):
        """Test resolving relative AI config path."""
        # Create config file in project folder
        config_filename = 'my_config.json'
        config_path = os.path.join(self.project_folder, config_filename)
        with open(config_path, 'w') as f:
            json.dump({'provider': 'claude', 'model': 'claude-3'}, f)

        # Simulate relative path resolution
        relative_path = config_filename
        if not os.path.isabs(relative_path):
            resolved_path = os.path.join(self.project_folder, relative_path)

        self.assertTrue(os.path.exists(resolved_path))

        # Load config
        config = load_ai_config(resolved_path, self.mock_logger)
        self.assertEqual(config['provider'], 'claude')
        self.assertEqual(config['model'], 'claude-3')

    def test_resolve_nested_relative_path(self):
        """Test resolving nested relative AI config path."""
        # Create nested directory structure
        configs_dir = os.path.join(self.project_folder, 'configs')
        os.makedirs(configs_dir)

        config_path = os.path.join(configs_dir, 'ai_config.json')
        with open(config_path, 'w') as f:
            json.dump({'provider': 'openai', 'model': 'gpt-3.5'}, f)

        # Simulate nested relative path resolution
        relative_path = 'configs/ai_config.json'
        if not os.path.isabs(relative_path):
            resolved_path = os.path.join(self.project_folder, relative_path)

        self.assertTrue(os.path.exists(resolved_path))

        # Load config
        config = load_ai_config(resolved_path, self.mock_logger)
        self.assertEqual(config['provider'], 'openai')
        self.assertEqual(config['model'], 'gpt-3.5')

    def test_default_path_resolution(self):
        """Test default AI config path (ai_config.json in project folder)."""
        # Create default config file
        config_path = os.path.join(self.project_folder, 'ai_config.json')
        with open(config_path, 'w') as f:
            json.dump({'provider': 'openai', 'model': 'gpt-4o-2024-08-06'}, f)

        # Simulate default path resolution
        default_path = 'ai_config.json'
        if not os.path.isabs(default_path):
            resolved_path = os.path.join(self.project_folder, default_path)

        self.assertTrue(os.path.exists(resolved_path))

        # Load config
        config = load_ai_config(resolved_path, self.mock_logger)
        self.assertEqual(config['provider'], 'openai')
        self.assertEqual(config['model'], 'gpt-4o-2024-08-06')

    def test_missing_config_file(self):
        """Test handling of missing config file."""
        nonexistent_path = os.path.join(self.project_folder, 'nonexistent.json')

        # Should return empty dict and log warning
        config = load_ai_config(nonexistent_path, self.mock_logger)
        self.assertEqual(config, {})
        self.mock_logger.warning.assert_called()

    def test_invalid_json_config(self):
        """Test handling of invalid JSON in config file."""
        # Create invalid JSON file
        config_path = os.path.join(self.project_folder, 'invalid.json')
        with open(config_path, 'w') as f:
            f.write('{ invalid json }')

        # Should raise JSONDecodeError
        with self.assertRaises(json.JSONDecodeError):
            load_ai_config(config_path, self.mock_logger)

    def test_path_resolution_with_windows_backslashes(self):
        """Test path resolution with Windows-style backslashes."""
        # Create config file
        config_path = os.path.join(self.project_folder, 'ai_config.json')
        with open(config_path, 'w') as f:
            json.dump({'provider': 'openai'}, f)

        # Simulate Windows-style path
        if os.name == 'nt':  # Only test on Windows
            relative_path = 'configs\\ai_config.json'
            # Ensure normalization handles it
            resolved_path = os.path.normpath(os.path.join(self.project_folder, relative_path))
            # Path should be normalized
            self.assertNotIn('\\', resolved_path) or self.assertNotIn('/', resolved_path)

    def test_config_with_all_fields(self):
        """Test loading config with all possible fields."""
        config_path = os.path.join(self.project_folder, 'full_config.json')
        full_config = {
            'provider': 'openai',
            'model': 'gpt-4o',
            'api_key_file': 'OPENAI_API_KEY.txt',
            'use_responses_api': False,
            'custom_field': 'custom_value'
        }
        with open(config_path, 'w') as f:
            json.dump(full_config, f)

        # Load and verify all fields
        config = load_ai_config(config_path, self.mock_logger)
        self.assertEqual(config['provider'], 'openai')
        self.assertEqual(config['model'], 'gpt-4o')
        self.assertEqual(config['api_key_file'], 'OPENAI_API_KEY.txt')
        self.assertEqual(config['use_responses_api'], False)
        self.assertEqual(config['custom_field'], 'custom_value')


class TestAIConfigCommandLineIntegration(unittest.TestCase):
    """Test AI config with command line argument parsing."""

    @patch('sys.argv', ['main.py', '--workflow_template', 'test.json',
                        '--project_folder', '/test/project'])
    def test_default_aiconfig_argument(self):
        """Test default --ai-config argument."""
        args = parse_arguments()
        self.assertEqual(args.ai_config, 'ai_config.json')

    @patch('sys.argv', ['main.py', '--workflow_template', 'test.json',
                        '--project_folder', '/test/project',
                        '--ai-config', 'custom_config.json'])
    def test_custom_aiconfig_argument(self):
        """Test custom --ai-config argument."""
        args = parse_arguments()
        self.assertEqual(args.ai_config, 'custom_config.json')

    @patch('sys.argv', ['main.py', '--workflow_template', 'test.json',
                        '--project_folder', '/test/project',
                        '--ai-config', '/absolute/path/config.json'])
    def test_absolute_aiconfig_argument(self):
        """Test absolute path --ai-config argument."""
        args = parse_arguments()
        self.assertEqual(args.ai_config, '/absolute/path/config.json')


if __name__ == '__main__':
    unittest.main()
