"""
Unit tests for core modules.

Tests:
- PromptEngine: prompt building, placeholder replacement
- APIExecutor: schema building, response parsing
- SelectionHelper: user selection validation
"""

import pytest
import json
from unittest.mock import Mock, patch
from core.prompt_engine import PromptEngine
from core.api_executor import APIExecutor
from core.selection_helper import SelectionHelper


class TestPromptEngine:
    """Test PromptEngine prompt building and placeholder replacement."""

    @pytest.fixture
    def prompt_engine(self):
        """Create PromptEngine instance with mock resolve function."""
        resolve_fn = Mock(return_value="resolved_value")
        user_inputs = {
            'tone': 'casual',
            'duration': {'value': 30},
            'selected_idea': 'Test idea'
        }
        return PromptEngine(resolve_reference_fn=resolve_fn, user_inputs=user_inputs)

    def test_build_prompt_static_only(self, prompt_engine):
        """Test building prompt with only static_prompt."""
        execution = {
            'prompt_structure': {
                'static_prompt': 'This is a static prompt.'
            }
        }

        prompt = prompt_engine.build_prompt(execution)

        assert prompt == 'This is a static prompt.'

    def test_build_prompt_with_dynamic_prompt(self, prompt_engine):
        """Test building prompt with static_prompt + dynamic_prompt."""
        execution = {
            'prompt_structure': {
                'static_prompt': 'Static part.',
                'dynamic_prompt': 'Dynamic part with {tone}.'
            },
            'dynamic_input': {
                'tone': '{tone}'
            }
        }

        prompt = prompt_engine.build_prompt(execution)

        assert 'Static part.' in prompt
        assert 'casual' in prompt

    def test_build_prompt_with_placeholder_replacement(self, prompt_engine):
        """Test that placeholders in dynamic_input are replaced with user_inputs values."""
        execution = {
            'prompt_structure': {
                'static_prompt': 'Generate content',
                'dynamic_prompt': 'Selected idea: {selected_idea}, Tone: {tone}'
            },
            'dynamic_input': {
                'selected_idea': '{selected_idea}',
                'tone': '{tone}'
            }
        }

        prompt = prompt_engine.build_prompt(execution)

        assert 'Generate content' in prompt
        assert 'Test idea' in prompt
        assert 'casual' in prompt

    def test_build_prompt_with_output_format(self, prompt_engine):
        """Test that prompt builds successfully with output_format."""
        execution = {
            'prompt_structure': {
                'static_prompt': 'Generate data.',
                'output_format': {
                    'name': 'string',
                    'age': 'integer'
                }
            }
        }

        prompt = prompt_engine.build_prompt(execution)

        # Just verify prompt builds without errors
        assert 'Generate data.' in prompt
        assert isinstance(prompt, str)
        assert len(prompt) > 0

    def test_build_prompt_with_reference_resolution(self, prompt_engine):
        """Test that $ref references are resolved via resolve_reference callback."""
        execution = {
            'prompt_structure': {
                'static_prompt': 'Use previous: {prev_value}'
            },
            'dynamic_input': {
                'prev_value': {'$ref': 'step1.final_output.value'}
            }
        }

        prompt = prompt_engine.build_prompt(execution, current_step_id='step2')

        # Verify resolve_reference was called (stored as resolve_reference not resolve_reference_fn)
        assert prompt_engine.resolve_reference.called


class TestAPIExecutor:
    """Test APIExecutor schema building and API execution."""

    @pytest.fixture
    def api_executor(self):
        """Create APIExecutor instance with mock AI provider."""
        mock_ai = Mock()
        return APIExecutor(ai_provider=mock_ai, cancel_event=None)

    def test_build_simple_schema(self, api_executor):
        """Test building simple flat schema."""
        schema = api_executor.build_simple_schema(
            schema_name="test_response",
            properties={
                'name': {'type': 'string'},
                'age': {'type': 'number'}
            },
            required=['name', 'age']
        )

        assert schema['json_schema']['name'] == 'test_response'
        assert 'schema' in schema['json_schema']
        assert schema['json_schema']['schema']['properties']['name']['type'] == 'string'
        assert schema['json_schema']['schema']['properties']['age']['type'] == 'number'
        assert 'name' in schema['json_schema']['schema']['required']

    def test_build_nested_schema(self, api_executor):
        """Test building nested schema with root properties."""
        schema = api_executor.build_nested_schema(
            schema_name="nested_response",
            root_properties={
                'items': {
                    'type': 'array',
                    'items': {
                        'type': 'object',
                        'properties': {
                            'id': {'type': 'number'},
                            'name': {'type': 'string'}
                        }
                    }
                }
            },
            root_required=['items']
        )

        assert schema['json_schema']['name'] == 'nested_response'
        assert 'items' in schema['json_schema']['schema']['properties']
        assert schema['json_schema']['schema']['properties']['items']['type'] == 'array'
        assert 'items' in schema['json_schema']['schema']['required']

    def test_execute_calls_ai_provider(self, api_executor):
        """Test that execute() calls ai_provider.call_api()."""
        mock_response = json.dumps({'result': 'success'})
        api_executor.ai_provider.call_api.return_value = mock_response

        result = api_executor.execute(
            prompt='Test prompt',
            system_message='System message',
            response_format={'name': 'test'}
        )

        # Verify call_api was called
        assert api_executor.ai_provider.call_api.called
        assert result == {'result': 'success'}

    def test_execute_parses_json_response(self, api_executor):
        """Test that execute() parses JSON response correctly."""
        mock_response = json.dumps({
            'data': {
                'count': 42,
                'items': ['a', 'b', 'c']
            }
        })
        api_executor.ai_provider.call_api.return_value = mock_response

        result = api_executor.execute(
            prompt='Test',
            system_message='System',
            response_format={}
        )

        assert result['data']['count'] == 42
        assert len(result['data']['items']) == 3


class TestSelectionHelper:
    """Test SelectionHelper user selection validation and handling."""

    @pytest.fixture
    def selection_helper(self):
        """Create SelectionHelper instance with mock logger."""
        return SelectionHelper(logger=Mock())

    def test_select_single_from_list_valid_input(self, selection_helper):
        """Test selecting single item with valid numeric input."""
        items = [
            {'name': 'Option 1', 'description': 'First option'},
            {'name': 'Option 2', 'description': 'Second option'},
            {'name': 'Option 3', 'description': 'Third option'}
        ]

        with patch('builtins.input', return_value='2'):
            result = selection_helper.select_single_from_list(
                items=items,
                prompt_text='Select option',
                display_fn=None,
                header=None
            )

        assert result == items[1]  # Second item (index 1)

    def test_select_single_from_list_invalid_then_valid(self, selection_helper):
        """Test selection retries on invalid input."""
        items = [{'name': 'Option 1'}, {'name': 'Option 2'}]

        with patch('builtins.input', side_effect=['0', '99', 'abc', '1']):
            result = selection_helper.select_single_from_list(
                items=items,
                prompt_text='Select',
                display_fn=None,
                header=None
            )

        assert result == items[0]

    def test_select_single_from_list_empty_list(self, selection_helper):
        """Test that empty list returns None."""
        with patch('builtins.input', return_value='1'):
            result = selection_helper.select_single_from_list(
                items=[],
                prompt_text='Select',
                display_fn=None,
                header=None
            )

        assert result is None

    def test_selection_helper_handles_empty_input(self, selection_helper):
        """Test that SelectionHelper handles empty input gracefully."""
        items = [{'name': 'Option'}]

        with patch('builtins.input', side_effect=['', '1']):
            result = selection_helper.select_single_from_list(
                items=items,
                prompt_text='Select',
                display_fn=None,
                header=None
            )

        # Should retry and eventually get valid input
        assert result == items[0]


class TestPromptEngineAdvanced:
    """Advanced tests for PromptEngine edge cases."""

    @pytest.fixture
    def prompt_engine(self):
        """Create PromptEngine with minimal setup."""
        return PromptEngine(
            resolve_reference_fn=Mock(),
            user_inputs={'key1': 'value1', 'key2': {'nested': 'value2'}}
        )

    def test_build_prompt_missing_placeholder(self, prompt_engine):
        """Test that missing placeholders are left as-is or handled gracefully."""
        execution = {
            'prompt_structure': {
                'static_prompt': 'Value: {nonexistent_key}'
            }
        }

        prompt = prompt_engine.build_prompt(execution)

        # Should not crash, placeholder may remain or be empty
        assert prompt is not None

    def test_build_prompt_complex_nested_structure(self, prompt_engine):
        """Test building prompt with complex nested output_format."""
        execution = {
            'prompt_structure': {
                'static_prompt': 'Generate complex data.',
                'output_format': {
                    'users': [
                        {
                            'profile': {
                                'name': 'string',
                                'email': 'string',
                                'settings': {
                                    'theme': 'string',
                                    'notifications': 'boolean'
                                }
                            }
                        }
                    ]
                }
            }
        }

        prompt = prompt_engine.build_prompt(execution)

        assert 'Generate complex data.' in prompt
        # Should include nested structure in some form
        assert prompt is not None


class TestAPIExecutorErrorHandling:
    """Test APIExecutor error handling and edge cases."""

    @pytest.fixture
    def api_executor(self):
        """Create APIExecutor with mock AI provider."""
        return APIExecutor(ai_provider=Mock(), cancel_event=None)

    def test_execute_invalid_json_response(self, api_executor):
        """Test that invalid JSON response raises appropriate error."""
        api_executor.ai_provider.call_api.return_value = "invalid json {{"

        with pytest.raises(json.JSONDecodeError):
            api_executor.execute(
                prompt='Test',
                system_message='System',
                response_format={}
            )

    def test_execute_empty_response(self, api_executor):
        """Test handling of empty response."""
        api_executor.ai_provider.call_api.return_value = ""

        with pytest.raises((json.JSONDecodeError, ValueError)):
            api_executor.execute(
                prompt='Test',
                system_message='System',
                response_format={}
            )

    def test_build_schema_with_no_properties(self, api_executor):
        """Test building schema with empty properties."""
        schema = api_executor.build_simple_schema(
            schema_name="empty_schema",
            properties={},
            required=[]
        )

        assert schema['json_schema']['name'] == 'empty_schema'
        assert 'schema' in schema['json_schema']
        assert schema['json_schema']['schema']['properties'] == {}


class TestSelectionHelperEdgeCases:
    """Test SelectionHelper edge cases and error handling."""

    @pytest.fixture
    def selection_helper(self):
        """Create SelectionHelper instance."""
        return SelectionHelper(logger=Mock())

    def test_select_from_single_item_list(self, selection_helper):
        """Test selection with only one item."""
        items = [{'name': 'Only Option'}]

        with patch('builtins.input', return_value='1'):
            result = selection_helper.select_single_from_list(
                items=items,
                prompt_text='Select',
                display_fn=None,
                header=None
            )

        assert result == items[0]

    def test_select_with_immediate_valid_input(self, selection_helper):
        """Test selection with immediately valid input."""
        items = [{'name': 'First'}, {'name': 'Second'}, {'name': 'Third'}]

        with patch('builtins.input', return_value='3'):
            result = selection_helper.select_single_from_list(
                items=items,
                prompt_text='Select',
                display_fn=None,
                header=None
            )

        assert result == items[2]
