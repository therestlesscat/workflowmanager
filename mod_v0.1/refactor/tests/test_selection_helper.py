"""
Unit tests for SelectionHelper module.

Tests user selection patterns and input validation.
"""

import pytest
from unittest.mock import Mock, patch
from core.selection_helper import SelectionHelper


class TestSelectionHelper:
    """Test SelectionHelper functionality."""

    @pytest.fixture
    def mock_logger(self):
        """Create mock logger."""
        logger = Mock()
        return logger

    @pytest.fixture
    def selection_helper(self, mock_logger):
        """Create SelectionHelper instance."""
        return SelectionHelper(mock_logger)

    def test_select_single_from_list_valid(self, selection_helper, mock_logger):
        """Test selecting a single item from list."""
        items = ['Option 1', 'Option 2', 'Option 3']

        with patch('builtins.input', return_value='2'):
            result = selection_helper.select_single_from_list(
                items=items,
                prompt_text="Choose one"
            )

        assert result == 'Option 2'

    def test_select_single_from_list_cancel(self, selection_helper):
        """Test cancelling selection."""
        items = ['Option 1', 'Option 2']

        with patch('builtins.input', return_value='c'):
            result = selection_helper.select_single_from_list(items=items)

        assert result is None

    def test_select_single_from_list_invalid_then_valid(self, selection_helper, mock_logger):
        """Test handling invalid input then valid input."""
        items = ['A', 'B', 'C']

        with patch('builtins.input', side_effect=['0', '4', 'invalid', '2']):
            result = selection_helper.select_single_from_list(items=items)

        assert result == 'B'
        # Should have logged errors for invalid inputs
        assert mock_logger.error.call_count == 3

    def test_select_single_from_list_empty(self, selection_helper, mock_logger):
        """Test selecting from empty list."""
        result = selection_helper.select_single_from_list(items=[])

        assert result is None
        assert mock_logger.error.called

    def test_select_single_from_list_with_display_fn(self, selection_helper):
        """Test selection with custom display function."""
        items = [{'name': 'Item 1'}, {'name': 'Item 2'}]

        def display_fn(item, idx):
            return f"[{idx}] {item['name']}"

        with patch('builtins.input', return_value='1'):
            result = selection_helper.select_single_from_list(
                items=items,
                display_fn=display_fn
            )

        assert result == {'name': 'Item 1'}

    def test_select_multiple_from_list_comma_separated(self, selection_helper):
        """Test multi-select with comma-separated input."""
        items = ['A', 'B', 'C', 'D']

        with patch('builtins.input', return_value='1,3,4'):
            result = selection_helper.select_multiple_from_list(items=items)

        assert result == ['A', 'C', 'D']

    def test_select_multiple_from_list_space_separated(self, selection_helper):
        """Test multi-select with space-separated input."""
        items = ['A', 'B', 'C']

        with patch('builtins.input', return_value='1 2 3'):
            result = selection_helper.select_multiple_from_list(items=items)

        assert result == ['A', 'B', 'C']

    def test_select_multiple_from_list_all(self, selection_helper):
        """Test selecting all items."""
        items = ['X', 'Y', 'Z']

        with patch('builtins.input', return_value='all'):
            result = selection_helper.select_multiple_from_list(
                items=items,
                allow_all=True
            )

        assert result == items
        # Should be a copy, not same list
        assert result is not items

    def test_select_multiple_from_list_cancel(self, selection_helper):
        """Test cancelling multi-select."""
        items = ['A', 'B']

        with patch('builtins.input', return_value='c'):
            result = selection_helper.select_multiple_from_list(items=items)

        assert result is None

    def test_select_multiple_from_list_invalid_then_valid(self, selection_helper, mock_logger):
        """Test multi-select with invalid inputs."""
        items = ['A', 'B', 'C']

        with patch('builtins.input', side_effect=['0,1', '1,5', 'invalid', '1,2']):
            result = selection_helper.select_multiple_from_list(items=items)

        assert result == ['A', 'B']
        assert mock_logger.error.call_count == 3

    def test_select_indices_from_range_valid(self, selection_helper):
        """Test selecting indices from range."""
        with patch('builtins.input', return_value='1,3,5'):
            result = selection_helper.select_indices_from_range(
                max_index=5,
                prompt_text="Select indices"
            )

        # Should return 0-based indices
        assert result == [0, 2, 4]

    def test_select_indices_from_range_all(self, selection_helper):
        """Test selecting all indices."""
        with patch('builtins.input', return_value='all'):
            result = selection_helper.select_indices_from_range(
                max_index=3,
                allow_all=True
            )

        assert result == [0, 1, 2]

    def test_get_number_input_valid(self, selection_helper):
        """Test getting number input."""
        with patch('builtins.input', return_value='42'):
            result = selection_helper.get_number_input(
                prompt_text="Enter number"
            )

        assert result == 42

    def test_get_number_input_with_range(self, selection_helper, mock_logger):
        """Test number input with min/max validation."""
        with patch('builtins.input', side_effect=['0', '101', '50']):
            result = selection_helper.get_number_input(
                prompt_text="Enter number",
                min_value=1,
                max_value=100
            )

        assert result == 50
        assert mock_logger.error.call_count == 2

    def test_get_number_input_cancel(self, selection_helper):
        """Test cancelling number input."""
        with patch('builtins.input', return_value='c'):
            result = selection_helper.get_number_input(prompt_text="Enter")

        assert result is None

    def test_get_number_input_invalid_then_valid(self, selection_helper, mock_logger):
        """Test handling non-numeric input."""
        with patch('builtins.input', side_effect=['abc', 'twelve', '12']):
            result = selection_helper.get_number_input(prompt_text="Enter")

        assert result == 12
        assert mock_logger.error.call_count == 2

    def test_confirm_action_yes(self, selection_helper):
        """Test confirmation with yes."""
        with patch('builtins.input', return_value='y'):
            result = selection_helper.confirm_action("Continue?")

        assert result is True

    def test_confirm_action_no(self, selection_helper):
        """Test confirmation with no."""
        with patch('builtins.input', return_value='n'):
            result = selection_helper.confirm_action("Continue?")

        assert result is False

    def test_confirm_action_default_yes(self, selection_helper):
        """Test default yes on empty input."""
        with patch('builtins.input', return_value=''):
            result = selection_helper.confirm_action(
                "Continue?",
                default_yes=True
            )

        assert result is True

    def test_confirm_action_default_no(self, selection_helper):
        """Test default no on empty input."""
        with patch('builtins.input', return_value=''):
            result = selection_helper.confirm_action(
                "Continue?",
                default_yes=False
            )

        assert result is False

    def test_confirm_action_invalid_then_valid(self, selection_helper, mock_logger):
        """Test handling invalid confirmation input."""
        with patch('builtins.input', side_effect=['maybe', 'sure', 'yes']):
            result = selection_helper.confirm_action("Continue?")

        assert result is True
        assert mock_logger.error.call_count == 2
