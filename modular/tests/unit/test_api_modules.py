"""
Unit tests for API modules
"""

import pytest
from unittest.mock import patch, MagicMock, Mock
from modules.api.api_call import APICallModule
from modules.api.openai_call import OpenAICallModule
from modules.api.anthropic_call import AnthropicCallModule
from engine.module_interface import ModuleExecutionError


@pytest.mark.unit
class TestAPICallModule:
    """Test APICallModule functionality"""

    def test_module_id(self):
        """Test module has correct ID"""
        module = APICallModule()
        assert module.module_id == "api.call"

    def test_inputs(self):
        """Test module declares correct inputs"""
        module = APICallModule()
        input_names = [i.name for i in module.inputs]

        assert "url" in input_names
        assert "method" in input_names
        assert "headers" in input_names
        assert "body" in input_names
        assert "timeout" in input_names

    def test_outputs(self):
        """Test module declares correct outputs"""
        module = APICallModule()
        output_names = [o.name for o in module.outputs]

        assert "response" in output_names
        assert "status_code" in output_names
        assert "headers" in output_names

    @patch('modules.api.api_call.requests')
    def test_basic_get_request(self, mock_requests, execution_context):
        """Test basic GET request"""
        # Setup mock response
        mock_response = Mock()
        mock_response.status_code = 200
        mock_response.json.return_value = {"data": "test"}
        mock_response.headers = {"Content-Type": "application/json"}
        mock_requests.request.return_value = mock_response

        module = APICallModule()
        inputs = {
            "url": "https://api.example.com/data",
            "method": "GET"
        }

        result = module.execute(inputs, execution_context)

        assert result["status_code"] == 200
        assert result["response"] == {"data": "test"}
        assert "Content-Type" in result["headers"]
        mock_requests.request.assert_called_once()

    @patch('modules.api.api_call.requests')
    def test_post_request_with_body(self, mock_requests, execution_context):
        """Test POST request with body"""
        mock_response = Mock()
        mock_response.status_code = 201
        mock_response.json.return_value = {"id": "123"}
        mock_response.headers = {}
        mock_requests.request.return_value = mock_response

        module = APICallModule()
        inputs = {
            "url": "https://api.example.com/create",
            "method": "POST",
            "body": {"name": "test"}
        }

        result = module.execute(inputs, execution_context)

        assert result["status_code"] == 201
        assert result["response"] == {"id": "123"}

    @patch('modules.api.api_call.requests')
    def test_custom_headers(self, mock_requests, execution_context):
        """Test request with custom headers"""
        mock_response = Mock()
        mock_response.status_code = 200
        mock_response.json.return_value = {}
        mock_response.headers = {}
        mock_requests.request.return_value = mock_response

        module = APICallModule()
        inputs = {
            "url": "https://api.example.com/data",
            "headers": {"Authorization": "Bearer token123"}
        }

        module.execute(inputs, execution_context)

        call_args = mock_requests.request.call_args
        assert call_args[1]["headers"]["Authorization"] == "Bearer token123"

    @patch('modules.api.api_call.requests')
    def test_non_json_response(self, mock_requests, execution_context):
        """Test handling of non-JSON response"""
        mock_response = Mock()
        mock_response.status_code = 200
        mock_response.json.side_effect = ValueError("Not JSON")
        mock_response.text = "Plain text response"
        mock_response.headers = {}
        mock_requests.request.return_value = mock_response

        module = APICallModule()
        inputs = {"url": "https://api.example.com/text"}

        result = module.execute(inputs, execution_context)

        assert result["response"] == {"text": "Plain text response"}

    @patch('modules.api.api_call.requests')
    def test_timeout_error(self, mock_requests, execution_context):
        """Test handling of timeout"""
        import requests
        mock_requests.exceptions = requests.exceptions
        mock_requests.request.side_effect = requests.exceptions.Timeout()

        module = APICallModule()
        inputs = {"url": "https://api.example.com/slow"}

        with pytest.raises(ModuleExecutionError) as exc_info:
            module.execute(inputs, execution_context)

        assert "timed out" in str(exc_info.value).lower()

    @patch('modules.api.api_call.requests')
    def test_connection_error(self, mock_requests, execution_context):
        """Test handling of connection error"""
        import requests
        mock_requests.exceptions = requests.exceptions
        mock_requests.request.side_effect = requests.exceptions.ConnectionError()

        module = APICallModule()
        inputs = {"url": "https://api.example.com/unreachable"}

        with pytest.raises(ModuleExecutionError) as exc_info:
            module.execute(inputs, execution_context)

        assert "connection" in str(exc_info.value).lower()

    def test_validation_missing_url(self):
        """Test validation fails when URL is missing"""
        module = APICallModule()
        inputs = {}

        is_valid, error = module.validate_inputs(inputs)
        assert not is_valid
        assert "url" in error.lower()


@pytest.mark.unit
class TestOpenAICallModule:
    """Test OpenAICallModule functionality"""

    def test_module_id(self):
        """Test module has correct ID"""
        module = OpenAICallModule()
        assert module.module_id == "api.openai"

    def test_inputs(self):
        """Test module declares correct inputs"""
        module = OpenAICallModule()
        input_names = [i.name for i in module.inputs]

        assert "prompt" in input_names
        assert "model" in input_names
        assert "temperature" in input_names
        assert "max_tokens" in input_names
        assert "api_key" in input_names

    def test_outputs(self):
        """Test module declares correct outputs"""
        module = OpenAICallModule()
        output_names = [o.name for o in module.outputs]

        assert "response" in output_names
        assert "model" in output_names
        assert "usage" in output_names

    @patch('modules.api.openai_call.OpenAI')
    def test_basic_completion(self, mock_openai_class, execution_context):
        """Test basic OpenAI completion"""
        # Setup mock
        mock_client = Mock()
        mock_openai_class.return_value = mock_client

        mock_response = Mock()
        mock_response.choices = [Mock(message=Mock(content="Hello, World!"))]
        mock_response.model = "gpt-4"
        mock_response.usage = Mock(
            prompt_tokens=10,
            completion_tokens=5,
            total_tokens=15
        )
        mock_client.chat.completions.create.return_value = mock_response

        module = OpenAICallModule()
        inputs = {
            "prompt": "Say hello",
            "api_key": "test-key-123"
        }

        result = module.execute(inputs, execution_context)

        assert result["response"] == "Hello, World!"
        assert result["model"] == "gpt-4"
        assert result["usage"]["total_tokens"] == 15

    @patch('modules.api.openai_call.OpenAI')
    def test_custom_model(self, mock_openai_class, execution_context):
        """Test using custom model"""
        mock_client = Mock()
        mock_openai_class.return_value = mock_client

        mock_response = Mock()
        mock_response.choices = [Mock(message=Mock(content="Response"))]
        mock_response.model = "gpt-3.5-turbo"
        mock_response.usage = Mock(prompt_tokens=5, completion_tokens=3, total_tokens=8)
        mock_client.chat.completions.create.return_value = mock_response

        module = OpenAICallModule()
        inputs = {
            "prompt": "Test",
            "model": "gpt-3.5-turbo",
            "api_key": "test-key"
        }

        result = module.execute(inputs, execution_context)

        assert result["model"] == "gpt-3.5-turbo"

    @patch.dict('os.environ', {'OPENAI_API_KEY': 'env-key-123'})
    @patch('modules.api.openai_call.OpenAI')
    def test_api_key_from_env(self, mock_openai_class, execution_context):
        """Test getting API key from environment"""
        mock_client = Mock()
        mock_openai_class.return_value = mock_client

        mock_response = Mock()
        mock_response.choices = [Mock(message=Mock(content="Test"))]
        mock_response.model = "gpt-4"
        mock_response.usage = Mock(prompt_tokens=1, completion_tokens=1, total_tokens=2)
        mock_client.chat.completions.create.return_value = mock_response

        module = OpenAICallModule()
        inputs = {"prompt": "Test"}

        module.execute(inputs, execution_context)

        # Verify OpenAI client was initialized with env key
        mock_openai_class.assert_called_with(api_key='env-key-123')

    def test_missing_api_key_error(self, execution_context):
        """Test error when API key is missing"""
        module = OpenAICallModule()
        inputs = {"prompt": "Test"}

        with patch.dict('os.environ', {}, clear=True):
            with pytest.raises(ModuleExecutionError) as exc_info:
                module.execute(inputs, execution_context)

            assert "api key" in str(exc_info.value).lower()

    def test_validation_missing_prompt(self):
        """Test validation fails when prompt is missing"""
        module = OpenAICallModule()
        inputs = {}

        is_valid, error = module.validate_inputs(inputs)
        assert not is_valid
        assert "prompt" in error.lower()


@pytest.mark.unit
class TestAnthropicCallModule:
    """Test AnthropicCallModule functionality"""

    def test_module_id(self):
        """Test module has correct ID"""
        module = AnthropicCallModule()
        assert module.module_id == "api.anthropic"

    def test_inputs(self):
        """Test module declares correct inputs"""
        module = AnthropicCallModule()
        input_names = [i.name for i in module.inputs]

        assert "prompt" in input_names
        assert "model" in input_names
        assert "temperature" in input_names
        assert "max_tokens" in input_names
        assert "api_key" in input_names

    def test_outputs(self):
        """Test module declares correct outputs"""
        module = AnthropicCallModule()
        output_names = [o.name for o in module.outputs]

        assert "response" in output_names
        assert "model" in output_names
        assert "usage" in output_names

    @patch('modules.api.anthropic_call.Anthropic')
    def test_basic_completion(self, mock_anthropic_class, execution_context):
        """Test basic Anthropic completion"""
        # Setup mock
        mock_client = Mock()
        mock_anthropic_class.return_value = mock_client

        mock_response = Mock()
        mock_response.content = [Mock(text="Hello from Claude!")]
        mock_response.model = "claude-3-5-sonnet-20241022"
        mock_response.usage = Mock(input_tokens=10, output_tokens=5)
        mock_client.messages.create.return_value = mock_response

        module = AnthropicCallModule()
        inputs = {
            "prompt": "Say hello",
            "api_key": "test-key-123"
        }

        result = module.execute(inputs, execution_context)

        assert result["response"] == "Hello from Claude!"
        assert result["model"] == "claude-3-5-sonnet-20241022"
        assert result["usage"]["total_tokens"] == 15

    @patch('modules.api.anthropic_call.Anthropic')
    def test_custom_parameters(self, mock_anthropic_class, execution_context):
        """Test using custom parameters"""
        mock_client = Mock()
        mock_anthropic_class.return_value = mock_client

        mock_response = Mock()
        mock_response.content = [Mock(text="Response")]
        mock_response.model = "claude-3-opus-20240229"
        mock_response.usage = Mock(input_tokens=5, output_tokens=3)
        mock_client.messages.create.return_value = mock_response

        module = AnthropicCallModule()
        inputs = {
            "prompt": "Test",
            "model": "claude-3-opus-20240229",
            "temperature": 0.5,
            "max_tokens": 1000,
            "api_key": "test-key"
        }

        result = module.execute(inputs, execution_context)

        # Verify parameters were passed correctly
        call_args = mock_client.messages.create.call_args
        assert call_args[1]["temperature"] == 0.5
        assert call_args[1]["max_tokens"] == 1000

    @patch.dict('os.environ', {'ANTHROPIC_API_KEY': 'env-key-456'})
    @patch('modules.api.anthropic_call.Anthropic')
    def test_api_key_from_env(self, mock_anthropic_class, execution_context):
        """Test getting API key from environment"""
        mock_client = Mock()
        mock_anthropic_class.return_value = mock_client

        mock_response = Mock()
        mock_response.content = [Mock(text="Test")]
        mock_response.model = "claude-3-5-sonnet-20241022"
        mock_response.usage = Mock(input_tokens=1, output_tokens=1)
        mock_client.messages.create.return_value = mock_response

        module = AnthropicCallModule()
        inputs = {"prompt": "Test"}

        module.execute(inputs, execution_context)

        # Verify Anthropic client was initialized with env key
        mock_anthropic_class.assert_called_with(api_key='env-key-456')

    def test_missing_api_key_error(self, execution_context):
        """Test error when API key is missing"""
        module = AnthropicCallModule()
        inputs = {"prompt": "Test"}

        with patch.dict('os.environ', {}, clear=True):
            with pytest.raises(ModuleExecutionError) as exc_info:
                module.execute(inputs, execution_context)

            assert "api key" in str(exc_info.value).lower()

    def test_validation_missing_prompt(self):
        """Test validation fails when prompt is missing"""
        module = AnthropicCallModule()
        inputs = {}

        is_valid, error = module.validate_inputs(inputs)
        assert not is_valid
        assert "prompt" in error.lower()
