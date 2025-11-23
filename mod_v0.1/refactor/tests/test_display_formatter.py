"""
Unit tests for DisplayFormatter module.

Tests display and formatting functionality.
"""

import pytest
from unittest.mock import Mock
from core.display_formatter import DisplayFormatter


class TestDisplayFormatter:
    """Test DisplayFormatter functionality."""

    @pytest.fixture
    def mock_logger(self):
        """Create mock logger."""
        logger = Mock()
        return logger

    @pytest.fixture
    def display(self, mock_logger):
        """Create DisplayFormatter instance."""
        return DisplayFormatter(mock_logger)

    def test_print_header(self, display, mock_logger):
        """Test printing header."""
        display.print_header("Test Header", char='=', width=40)

        # Should log 3 times: separator, title, separator
        assert mock_logger.info.call_count == 3
        calls = [call[0][0] for call in mock_logger.info.call_args_list]

        assert calls[0] == '\n' + '=' * 40
        assert calls[1] == 'Test Header'
        assert calls[2] == '=' * 40 + '\n'

    def test_print_section(self, display, mock_logger):
        """Test printing section."""
        display.print_section("Section Title", char='─', width=30)

        assert mock_logger.info.call_count == 2
        calls = [call[0][0] for call in mock_logger.info.call_args_list]

        assert calls[0] == '\nSection Title'
        assert calls[1] == '─' * 30

    def test_print_prompts_with_char_count(self, display, mock_logger):
        """Test printing prompts with character counts."""
        prompts = {
            'prompt_one': 'Short prompt',
            'prompt_two': 'Longer prompt text here'
        }

        display.print_prompts(
            prompts=prompts,
            title="Test Prompts",
            show_char_count=True
        )

        # Verify header was printed
        logged = [call[0][0] for call in mock_logger.info.call_args_list]
        assert any('Test Prompts' in str(log) for log in logged)

        # Verify prompts were displayed with char counts
        all_logged = ' '.join(str(log) for log in logged)
        assert 'Prompt One (12 characters):' in all_logged
        assert 'Prompt Two (24 characters):' in all_logged

    def test_print_prompts_without_char_count(self, display, mock_logger):
        """Test printing prompts without character counts."""
        prompts = {'test': 'value'}

        display.print_prompts(
            prompts=prompts,
            show_char_count=False
        )

        logged = [str(call[0][0]) for call in mock_logger.info.call_args_list]
        all_logged = ' '.join(logged)

        # Should not contain character count
        assert 'characters' not in all_logged

    def test_print_video_prompts_motion_only(self, display, mock_logger):
        """Test printing only Motion 2.0 prompts."""
        motion_prompts = {
            'detailed_technical': 'Tech prompt',
            'simplified_cinematic': 'Simple prompt'
        }

        display.print_video_prompts(
            motion_2_0=motion_prompts,
            midjourney_animate=None
        )

        logged = ' '.join(str(call[0][0]) for call in mock_logger.info.call_args_list)

        assert '📹 MOTION 2.0 PROMPTS' in logged
        assert 'Detailed Technical' in logged
        assert '🎬 MIDJOURNEY' not in logged

    def test_print_video_prompts_both(self, display, mock_logger):
        """Test printing both video prompt types."""
        motion = {'detailed_technical': 'Motion prompt'}
        midjourney = {'cinematic_description': 'MJ prompt'}

        display.print_video_prompts(
            motion_2_0=motion,
            midjourney_animate=midjourney
        )

        logged = ' '.join(str(call[0][0]) for call in mock_logger.info.call_args_list)

        assert '📹 MOTION 2.0 PROMPTS' in logged
        assert '🎬 MIDJOURNEY ANIMATE PROMPTS' in logged

    def test_print_music_prompts(self, display, mock_logger):
        """Test printing music prompts."""
        display.print_music_prompts(
            track_title="Epic Theme",
            technical="Technical prompt here",
            theatrical="Theatrical prompt here"
        )

        logged = ' '.join(str(call[0][0]) for call in mock_logger.info.call_args_list)

        assert 'Epic Theme' in logged
        assert '🎵 ELEVENLABS MUSIC PROMPT (TECHNICAL)' in logged
        assert '🎵 ELEVENLABS MUSIC PROMPT (THEATRICAL/CINEMATIC)' in logged
        assert 'Technical prompt here' in logged
        assert 'Theatrical prompt here' in logged

    def test_print_options_list(self, display, mock_logger):
        """Test printing options list."""
        options = [
            {'name': 'Option 1', 'description': 'First option'},
            {'name': 'Option 2', 'description': 'Second option'}
        ]

        display.print_options_list(
            options=options,
            title="Choose One",
            name_key='name',
            description_key='description'
        )

        logged = ' '.join(str(call[0][0]) for call in mock_logger.info.call_args_list)

        assert 'Choose One' in logged
        assert '1. Option 1' in logged
        assert '2. Option 2' in logged
        assert 'First option' in logged

    def test_print_options_list_with_max_items(self, display, mock_logger):
        """Test limiting number of displayed options."""
        options = [f"Option {i}" for i in range(10)]

        display.print_options_list(
            options=options,
            max_items=3
        )

        # Should only display first 3
        logged_text = ' '.join(str(call[0][0]) for call in mock_logger.info.call_args_list)

        assert 'Option 0' in logged_text
        assert 'Option 1' in logged_text
        assert 'Option 2' in logged_text
        assert 'Option 9' not in logged_text

    def test_print_summary(self, display, mock_logger):
        """Test printing summary."""
        items = {
            'Total Items': 10,
            'Status': 'Complete',
            'Items List': ['a', 'b', 'c']
        }

        display.print_summary(items, title="Summary")

        logged = [str(call[0][0]) for call in mock_logger.info.call_args_list]
        all_logged = ' '.join(logged)

        assert 'Summary' in all_logged
        assert 'Total Items: 10' in all_logged
        assert 'Status: Complete' in all_logged
        assert 'Items List: 3 items' in all_logged  # Lists show count

    def test_print_preview_list_numbered(self, display, mock_logger):
        """Test printing preview list with numbers."""
        items = [
            'Short text',
            'A' * 150  # Long text
        ]

        display.print_preview_list(
            items=items,
            title="Preview",
            preview_length=100,
            numbered=True
        )

        logged = [str(call[0][0]) for call in mock_logger.info.call_args_list]

        # Check numbering
        assert any('1. Short text' in log for log in logged)
        # Check truncation
        assert any('...' in log and len(log) < 150 for log in logged if 'AAA' in log)

    def test_print_preview_list_unnumbered(self, display, mock_logger):
        """Test printing preview list without numbers."""
        items = ['Item 1', 'Item 2']

        display.print_preview_list(
            items=items,
            numbered=False
        )

        logged = [str(call[0][0]) for call in mock_logger.info.call_args_list]
        all_logged = ' '.join(logged)

        assert '- Item 1' in all_logged
        assert '- Item 2' in all_logged

    def test_print_separator(self, display, mock_logger):
        """Test printing separator."""
        display.print_separator(char='*', width=50)

        mock_logger.info.assert_called_once_with('*' * 50)

    def test_print_success(self, display, mock_logger):
        """Test printing success message."""
        display.print_success("Operation completed")

        logged = str(mock_logger.info.call_args[0][0])
        assert '✓' in logged
        assert 'Operation completed' in logged

    def test_print_warning(self, display, mock_logger):
        """Test printing warning message."""
        display.print_warning("Be careful")

        logged = str(mock_logger.warning.call_args[0][0])
        assert '⚠️' in logged or 'warning' in logged.lower()
        assert 'Be careful' in logged

    def test_print_error(self, display, mock_logger):
        """Test printing error message."""
        display.print_error("Something failed")

        logged = str(mock_logger.error.call_args[0][0])
        assert '❌' in logged or 'error' in logged.lower()
        assert 'Something failed' in logged
