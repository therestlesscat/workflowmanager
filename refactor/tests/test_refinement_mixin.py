"""
Unit tests for RefinementMixin module.

Tests refinement workflow functionality.
"""

import pytest
from unittest.mock import Mock, MagicMock, patch
from datetime import datetime
from core.refinement_mixin import RefinementMixin


class TestRefinementMixin:
    """Test RefinementMixin functionality."""

    @pytest.fixture
    def mock_components(self):
        """Create mock components."""
        selection = Mock()
        display = Mock()
        prompt_engine = Mock()
        api_executor = Mock()
        logger = Mock()

        return {
            'selection': selection,
            'display': display,
            'prompt_engine': prompt_engine,
            'api_executor': api_executor,
            'logger': logger
        }

    @pytest.fixture
    def refinement_mixin(self, mock_components):
        """Create RefinementMixin instance."""
        return RefinementMixin(**mock_components)

    def test_refine_with_selection_success(self, refinement_mixin, mock_components):
        """Test successful refinement with key selection."""
        current_data = {
            'prompt1': 'Original text 1',
            'prompt2': 'Original text 2'
        }
        refinement_history = []
        available_keys = ['prompt1', 'prompt2']

        # Mock user selections
        mock_components['selection'].select_indices_from_range.return_value = [0]  # Select prompt1

        # Mock API response
        mock_components['api_executor'].execute.return_value = {
            'prompt1': 'Refined text 1'
        }

        # Mock prompt building
        mock_components['prompt_engine'].build_refinement_prompt.return_value = "Mock prompt"

        # Mock input for feedback
        with patch('builtins.input', side_effect=['Great feedback', '']):
            result = refinement_mixin.refine_with_selection(
                current_data=current_data,
                refinement_history=refinement_history,
                available_keys=available_keys,
                task_description="Test Prompts",
                response_format={'test': 'schema'}
            )

        # Verify result
        assert result is not None
        assert 'data' in result
        assert 'history_entry' in result
        assert result['data']['prompt1'] == 'Refined text 1'
        assert result['data']['prompt2'] == 'Original text 2'  # Unchanged

        # Verify history entry structure
        history = result['history_entry']
        assert 'timestamp' in history
        assert 'iteration' in history
        assert history['iteration'] == 1
        assert 'refined_keys' in history
        assert 'refinement_requests' in history

    def test_refine_with_selection_cancel(self, refinement_mixin, mock_components):
        """Test cancelling refinement."""
        current_data = {'prompt1': 'test'}

        # Mock cancel on key selection
        mock_components['selection'].select_indices_from_range.return_value = None

        result = refinement_mixin.refine_with_selection(
            current_data=current_data,
            refinement_history=[],
            available_keys=['prompt1'],
            task_description="Test"
        )

        assert result is None

    def test_refine_with_selection_no_feedback(self, refinement_mixin, mock_components):
        """Test refinement with no feedback provided."""
        current_data = {'prompt1': 'test'}

        mock_components['selection'].select_indices_from_range.return_value = [0]

        # Mock empty feedback
        with patch('builtins.input', return_value=''):
            result = refinement_mixin.refine_with_selection(
                current_data=current_data,
                refinement_history=[],
                available_keys=['prompt1'],
                task_description="Test"
            )

        assert result is None

    def test_refine_with_selection_api_error(self, refinement_mixin, mock_components):
        """Test handling API error during refinement."""
        current_data = {'prompt1': 'test'}

        mock_components['selection'].select_indices_from_range.return_value = [0]
        mock_components['prompt_engine'].build_refinement_prompt.return_value = "prompt"

        # Mock API error
        mock_components['api_executor'].execute.side_effect = Exception("API Error")

        with patch('builtins.input', side_effect=['feedback', '']):
            result = refinement_mixin.refine_with_selection(
                current_data=current_data,
                refinement_history=[],
                available_keys=['prompt1'],
                task_description="Test"
            )

        assert result is None

    def test_refine_with_selection_nested_response(self, refinement_mixin, mock_components):
        """Test handling nested response format."""
        current_data = {'prompt1': 'test'}

        mock_components['selection'].select_indices_from_range.return_value = [0]
        mock_components['prompt_engine'].build_refinement_prompt.return_value = "prompt"

        # Mock nested response (common format)
        mock_components['api_executor'].execute.return_value = {
            'prompts': {
                'prompt1': 'refined'
            }
        }

        with patch('builtins.input', side_effect=['feedback', '']):
            result = refinement_mixin.refine_with_selection(
                current_data=current_data,
                refinement_history=[],
                available_keys=['prompt1'],
                task_description="Test"
            )

        assert result['data']['prompt1'] == 'refined'

    def test_refine_with_full_feedback_success(self, refinement_mixin, mock_components):
        """Test refinement with full feedback (all fields at once)."""
        current_data = {
            'field1': 'value1',
            'field2': 'value2'
        }

        mock_components['prompt_engine'].build_refinement_prompt.return_value = "prompt"
        mock_components['api_executor'].execute.return_value = {
            'field1': 'new_value1',
            'field2': 'new_value2'
        }

        with patch('builtins.input', side_effect=['Overall feedback', '']):
            result = refinement_mixin.refine_with_full_feedback(
                current_data=current_data,
                refinement_history=[],
                task_description="Test",
                feedback_prompt="Provide feedback"
            )

        assert result is not None
        assert result['data']['field1'] == 'new_value1'
        assert result['data']['field2'] == 'new_value2'

        # Verify history entry
        history = result['history_entry']
        assert history['feedback'] == 'Overall feedback'
        assert 'previous_values' in history
        assert 'new_values' in history

    def test_refine_with_full_feedback_no_feedback(self, refinement_mixin, mock_components):
        """Test full feedback refinement with no feedback."""
        current_data = {'field': 'value'}

        with patch('builtins.input', return_value=''):
            result = refinement_mixin.refine_with_full_feedback(
                current_data=current_data,
                refinement_history=[],
                task_description="Test",
                feedback_prompt="Feedback"
            )

        assert result is None

    def test_add_history_entry(self):
        """Test adding history entry to step output."""
        step_output = {}
        history_entry = {
            'iteration': 1,
            'timestamp': 'now'
        }

        RefinementMixin.add_history_entry(step_output, history_entry)

        assert 'refinement_history' in step_output
        assert len(step_output['refinement_history']) == 1
        assert step_output['refinement_history'][0] == history_entry

    def test_add_history_entry_custom_key(self):
        """Test adding history entry with custom key."""
        step_output = {}
        history_entry = {'data': 'test'}

        RefinementMixin.add_history_entry(
            step_output,
            history_entry,
            history_key='custom_history'
        )

        assert 'custom_history' in step_output
        assert step_output['custom_history'][0] == history_entry

    def test_add_history_entry_multiple(self):
        """Test adding multiple history entries."""
        step_output = {'refinement_history': [{'iteration': 1}]}

        RefinementMixin.add_history_entry(
            step_output,
            {'iteration': 2}
        )

        assert len(step_output['refinement_history']) == 2
        assert step_output['refinement_history'][1]['iteration'] == 2

    def test_get_refinement_history_exists(self):
        """Test getting existing refinement history."""
        step_output = {
            'refinement_history': [
                {'iteration': 1},
                {'iteration': 2}
            ]
        }

        history = RefinementMixin.get_refinement_history(step_output)

        assert len(history) == 2
        assert history[0]['iteration'] == 1

    def test_get_refinement_history_empty(self):
        """Test getting history when none exists."""
        step_output = {}

        history = RefinementMixin.get_refinement_history(step_output)

        assert history == []

    def test_get_refinement_history_custom_key(self):
        """Test getting history with custom key."""
        step_output = {
            'custom_history': [{'data': 'test'}]
        }

        history = RefinementMixin.get_refinement_history(
            step_output,
            history_key='custom_history'
        )

        assert len(history) == 1
        assert history[0]['data'] == 'test'

    def test_refine_with_selection_with_history(self, refinement_mixin, mock_components):
        """Test refinement with existing history."""
        current_data = {'prompt1': 'test'}
        refinement_history = [
            {
                'iteration': 1,
                'timestamp': '2024-01-01',
                'feedback': 'Previous feedback'
            }
        ]

        mock_components['selection'].select_indices_from_range.return_value = [0]
        mock_components['prompt_engine'].build_refinement_prompt.return_value = "prompt"
        mock_components['api_executor'].execute.return_value = {'prompt1': 'refined'}

        with patch('builtins.input', side_effect=['New feedback', '']):
            result = refinement_mixin.refine_with_selection(
                current_data=current_data,
                refinement_history=refinement_history,
                available_keys=['prompt1'],
                task_description="Test"
            )

        # Verify iteration number is incremented
        assert result['history_entry']['iteration'] == 2

    def test_refine_with_selection_character_limits(self, refinement_mixin, mock_components):
        """Test that character limits are passed to prompt engine."""
        current_data = {'prompt1': 'test'}
        character_limits = {'prompt1': 1500}

        mock_components['selection'].select_indices_from_range.return_value = [0]
        mock_components['prompt_engine'].build_refinement_prompt.return_value = "prompt"
        mock_components['api_executor'].execute.return_value = {'prompt1': 'refined'}

        with patch('builtins.input', side_effect=['feedback', '']):
            refinement_mixin.refine_with_selection(
                current_data=current_data,
                refinement_history=[],
                available_keys=['prompt1'],
                task_description="Test",
                character_limits=character_limits
            )

        # Verify character limits were passed
        call_kwargs = mock_components['prompt_engine'].build_refinement_prompt.call_args[1]
        assert call_kwargs['character_limits'] == character_limits
