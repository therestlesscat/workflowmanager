"""
Unit tests for APIExecutor module.

Tests API execution, schema building, and response parsing.
"""

import pytest
from unittest.mock import Mock, MagicMock
from core.api_executor import APIExecutor


class TestAPIExecutor:
    """Test APIExecutor functionality."""

    @pytest.fixture
    def mock_ai_provider(self):
        """Create mock AI provider."""
        provider = Mock()
        provider.call_api = Mock(return_value='{"result": "success"}')
        return provider

    @pytest.fixture
    def api_executor(self, mock_ai_provider):
        """Create APIExecutor instance."""
        return APIExecutor(mock_ai_provider, cancel_event=None)

    def test_execute_simple_text(self, api_executor, mock_ai_provider):
        """Test simple text-only API execution."""
        result = api_executor.execute(
            prompt="Test prompt",
            system_message="Test system",
            response_format=None
        )

        # Verify API was called
        assert mock_ai_provider.call_api.called
        call_args = mock_ai_provider.call_api.call_args

        # Check messages structure
        messages = call_args[0][0]
        assert len(messages) == 2
        assert messages[0]['role'] == 'system'
        assert messages[0]['content'] == 'Test system'
        assert messages[1]['role'] == 'user'
        assert messages[1]['content'] == 'Test prompt'

        # Check result
        assert result == {"result": "success"}

    def test_execute_with_image(self, api_executor, mock_ai_provider):
        """Test multimodal execution with image."""
        result = api_executor.execute(
            prompt="Analyze this image",
            include_image=("base64imagedata", "png")
        )

        messages = mock_ai_provider.call_api.call_args[0][0]
        user_message = messages[1]

        # Check multimodal message structure
        assert user_message['role'] == 'user'
        assert isinstance(user_message['content'], list)
        assert len(user_message['content']) == 2

        # Check text part
        assert user_message['content'][0]['type'] == 'text'
        assert user_message['content'][0]['text'] == 'Analyze this image'

        # Check image part
        assert user_message['content'][1]['type'] == 'image_url'
        assert 'data:image/png;base64,base64imagedata' in user_message['content'][1]['image_url']['url']

    def test_build_simple_schema(self):
        """Test building simple JSON schema."""
        properties = {
            'name': {'type': 'string'},
            'age': {'type': 'number'}
        }

        schema = APIExecutor.build_simple_schema(
            schema_name='test_schema',
            properties=properties,
            required=['name', 'age']
        )

        assert schema['type'] == 'json_schema'
        assert schema['json_schema']['name'] == 'test_schema'
        assert schema['json_schema']['strict'] is True
        assert schema['json_schema']['schema']['type'] == 'object'
        assert schema['json_schema']['schema']['properties'] == properties
        assert schema['json_schema']['schema']['required'] == ['name', 'age']
        assert schema['json_schema']['schema']['additionalProperties'] is False

    def test_build_simple_schema_default_required(self):
        """Test that required defaults to all properties."""
        properties = {
            'field1': {'type': 'string'},
            'field2': {'type': 'string'}
        }

        schema = APIExecutor.build_simple_schema(
            schema_name='test',
            properties=properties
        )

        assert set(schema['json_schema']['schema']['required']) == {'field1', 'field2'}

    def test_build_nested_schema(self):
        """Test building nested JSON schema."""
        root_properties = {
            'user': {
                'type': 'object',
                'properties': {
                    'name': {'type': 'string'},
                    'email': {'type': 'string'}
                },
                'required': ['name', 'email'],
                'additionalProperties': False
            }
        }

        schema = APIExecutor.build_nested_schema(
            schema_name='nested_test',
            root_properties=root_properties,
            root_required=['user']
        )

        assert schema['type'] == 'json_schema'
        assert schema['json_schema']['name'] == 'nested_test'
        assert schema['json_schema']['schema']['properties'] == root_properties
        assert schema['json_schema']['schema']['required'] == ['user']

    def test_build_prompts_schema_with_limits(self):
        """Test building prompts schema with maxLength constraints."""
        model_configs = {
            'model1': {'max_length': 1500},
            'model2': {'max_length': 2000},
            'model3': {}  # No max_length
        }

        schema = APIExecutor.build_prompts_schema_with_limits(
            model_configs=model_configs,
            selected_models=['model1', 'model2', 'model3']
        )

        prompts_props = schema['json_schema']['schema']['properties']['prompts']['properties']

        # Check maxLength applied
        assert prompts_props['model1']['maxLength'] == 1500
        assert prompts_props['model2']['maxLength'] == 2000

        # Check model without limit
        assert 'maxLength' not in prompts_props['model3']

        # Check all are strings
        assert all(p['type'] == 'string' for p in prompts_props.values())

    def test_build_prompts_schema_default_models(self):
        """Test that selected_models defaults to all models."""
        model_configs = {
            'model1': {'max_length': 1000},
            'model2': {'max_length': 2000}
        }

        schema = APIExecutor.build_prompts_schema_with_limits(
            model_configs=model_configs
        )

        prompts_props = schema['json_schema']['schema']['properties']['prompts']['properties']
        assert set(prompts_props.keys()) == {'model1', 'model2'}

    def test_extract_character_limits(self):
        """Test extracting character limits from model configs."""
        model_configs = {
            'model1': {'max_length': 1500, 'other': 'data'},
            'model2': {'max_length': 2000},
            'model3': {'other': 'data'}  # No max_length
        }

        limits = APIExecutor.extract_character_limits(
            model_configs=model_configs,
            selected_models=['model1', 'model2', 'model3']
        )

        assert limits == {
            'model1': 1500,
            'model2': 2000
        }
        # model3 not included since it has no max_length

    def test_execute_with_response_format(self, api_executor, mock_ai_provider):
        """Test execution with response format."""
        response_format = {
            'type': 'json_schema',
            'json_schema': {'name': 'test'}
        }

        api_executor.execute(
            prompt="Test",
            response_format=response_format
        )

        # Verify response_format was passed to API
        call_kwargs = mock_ai_provider.call_api.call_args[1]
        assert call_kwargs['response_format'] == response_format

    def test_execute_default_system_message(self, api_executor, mock_ai_provider):
        """Test default system message is used when none provided."""
        api_executor.execute(prompt="Test")

        messages = mock_ai_provider.call_api.call_args[0][0]
        assert "creative content" in messages[0]['content'].lower()
        assert "json" in messages[0]['content'].lower()
