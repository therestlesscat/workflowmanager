"""
Unit tests for user input modules
"""

import pytest
from unittest.mock import patch, MagicMock
from modules.user.text_input import TextInputModule
from modules.user.select_from_list import SelectFromListModule
from modules.user.confirm import ConfirmModule
from engine.module_interface import ModuleExecutionError


@pytest.mark.unit
class TestTextInputModule:
    """Test TextInputModule functionality"""

    def test_module_id(self):
        """Test module has correct ID"""
        module = TextInputModule()
        assert module.module_id == "user.text_input"

    def test_inputs(self):
        """Test module declares correct inputs"""
        module = TextInputModule()
        input_names = [i.name for i in module.inputs]

        assert "prompt" in input_names
        assert "default" in input_names
        assert "allow_empty" in input_names

    def test_outputs(self):
        """Test module declares correct outputs"""
        module = TextInputModule()
        output_names = [o.name for o in module.outputs]

        assert "value" in output_names

    @patch('builtins.input', return_value='test input')
    def test_basic_input(self, mock_input, execution_context):
        """Test basic text input"""
        module = TextInputModule()
        inputs = {"prompt": "Enter text"}

        result = module.execute(inputs, execution_context)

        assert result["value"] == "test input"
        mock_input.assert_called_once_with("Enter text: ")

    @patch('builtins.input', return_value='')
    def test_input_with_default(self, mock_input, execution_context):
        """Test input with default value when user presses Enter"""
        module = TextInputModule()
        inputs = {
            "prompt": "Enter name",
            "default": "World"
        }

        result = module.execute(inputs, execution_context)

        assert result["value"] == "World"
        mock_input.assert_called_once_with("Enter name [World]: ")

    @patch('builtins.input', return_value='custom value')
    def test_input_overrides_default(self, mock_input, execution_context):
        """Test that user input overrides default value"""
        module = TextInputModule()
        inputs = {
            "prompt": "Enter name",
            "default": "World"
        }

        result = module.execute(inputs, execution_context)

        assert result["value"] == "custom value"

    @patch('builtins.input', return_value='')
    def test_allow_empty_input(self, mock_input, execution_context):
        """Test allowing empty input"""
        module = TextInputModule()
        inputs = {
            "prompt": "Optional input",
            "allow_empty": True
        }

        result = module.execute(inputs, execution_context)

        assert result["value"] == ""

    @patch('builtins.input', side_effect=['', '', 'valid input'])
    def test_retry_on_empty_input(self, mock_input, execution_context):
        """Test that module retries when empty input not allowed"""
        module = TextInputModule()
        inputs = {
            "prompt": "Required input",
            "allow_empty": False
        }

        result = module.execute(inputs, execution_context)

        assert result["value"] == "valid input"
        assert mock_input.call_count == 3
        # Verify retry logic worked (empty inputs were rejected)

    @patch('builtins.input', return_value='  trimmed  ')
    def test_input_trimming(self, mock_input, execution_context):
        """Test that input is stripped of whitespace"""
        module = TextInputModule()
        inputs = {"prompt": "Enter text"}

        result = module.execute(inputs, execution_context)

        assert result["value"] == "trimmed"

    @patch('builtins.input', side_effect=KeyboardInterrupt())
    def test_keyboard_interrupt(self, mock_input, execution_context):
        """Test handling of keyboard interrupt (Ctrl+C)"""
        module = TextInputModule()
        inputs = {"prompt": "Enter text"}

        with pytest.raises(ModuleExecutionError) as exc_info:
            module.execute(inputs, execution_context)

        assert "interrupted" in str(exc_info.value).lower()

    @patch('builtins.input', side_effect=EOFError())
    def test_eof_error(self, mock_input, execution_context):
        """Test handling of EOF (Ctrl+D)"""
        module = TextInputModule()
        inputs = {"prompt": "Enter text"}

        with pytest.raises(ModuleExecutionError) as exc_info:
            module.execute(inputs, execution_context)

        assert "stream closed" in str(exc_info.value).lower()

    def test_validation_missing_prompt(self):
        """Test validation fails when prompt is missing"""
        module = TextInputModule()
        inputs = {}

        is_valid, error = module.validate_inputs(inputs)
        assert not is_valid
        assert "prompt" in error.lower()

    @patch('builtins.input', return_value='multiline\ntext')
    def test_multiline_input(self, mock_input, execution_context):
        """Test that module handles multiline input"""
        module = TextInputModule()
        inputs = {"prompt": "Enter text"}

        result = module.execute(inputs, execution_context)

        # Should preserve multiline content
        assert "multiline\ntext" in result["value"]

    @patch('builtins.input', return_value='special chars: !@#$%^&*()')
    def test_special_characters(self, mock_input, execution_context):
        """Test handling of special characters"""
        module = TextInputModule()
        inputs = {"prompt": "Enter text"}

        result = module.execute(inputs, execution_context)

        assert result["value"] == "special chars: !@#$%^&*()"


@pytest.mark.unit
class TestSelectFromListModule:
    """Test SelectFromListModule functionality"""

    def test_module_id(self):
        """Test module has correct ID"""
        module = SelectFromListModule()
        assert module.module_id == "user.select_from_list"

    def test_inputs(self):
        """Test module declares correct inputs"""
        module = SelectFromListModule()
        input_names = [i.name for i in module.inputs]

        assert "prompt" in input_names
        assert "options" in input_names
        assert "default" in input_names
        assert "show_index" in input_names

    def test_outputs(self):
        """Test module declares correct outputs"""
        module = SelectFromListModule()
        output_names = [o.name for o in module.outputs]

        assert "value" in output_names
        assert "index" in output_names

    @patch('builtins.input', return_value='2')
    def test_basic_selection(self, mock_input, execution_context):
        """Test basic option selection"""
        module = SelectFromListModule()
        inputs = {
            "prompt": "Choose an option",
            "options": ["Option A", "Option B", "Option C"]
        }

        result = module.execute(inputs, execution_context)

        assert result["value"] == "Option B"
        assert result["index"] == 1

    @patch('builtins.input', return_value='1')
    def test_first_option(self, mock_input, execution_context):
        """Test selecting first option"""
        module = SelectFromListModule()
        inputs = {
            "prompt": "Choose",
            "options": ["First", "Second"]
        }

        result = module.execute(inputs, execution_context)

        assert result["value"] == "First"
        assert result["index"] == 0

    @patch('builtins.input', return_value='')
    def test_selection_with_default(self, mock_input, execution_context):
        """Test using default selection"""
        module = SelectFromListModule()
        inputs = {
            "prompt": "Choose an option",
            "options": ["Option A", "Option B", "Option C"],
            "default": 1
        }

        result = module.execute(inputs, execution_context)

        assert result["value"] == "Option B"
        assert result["index"] == 1

    @patch('builtins.input', side_effect=['0', '5', 'abc', '2'])
    def test_invalid_selections_retry(self, mock_input, execution_context):
        """Test retry on invalid selections"""
        module = SelectFromListModule()
        inputs = {
            "prompt": "Choose",
            "options": ["A", "B", "C"]
        }

        result = module.execute(inputs, execution_context)

        assert result["value"] == "B"
        assert mock_input.call_count == 4

    @patch('builtins.input', return_value='1')
    def test_without_index_display(self, mock_input, execution_context):
        """Test selection without showing indices"""
        module = SelectFromListModule()
        inputs = {
            "prompt": "Choose",
            "options": ["A", "B"],
            "show_index": False
        }

        result = module.execute(inputs, execution_context)

        assert result["value"] == "A"

    @patch('builtins.input', side_effect=KeyboardInterrupt())
    def test_keyboard_interrupt(self, mock_input, execution_context):
        """Test handling of keyboard interrupt"""
        module = SelectFromListModule()
        inputs = {
            "prompt": "Choose",
            "options": ["A", "B"]
        }

        with pytest.raises(ModuleExecutionError) as exc_info:
            module.execute(inputs, execution_context)

        assert "interrupted" in str(exc_info.value).lower()

    @patch('builtins.input', side_effect=EOFError())
    def test_eof_error(self, mock_input, execution_context):
        """Test handling of EOF"""
        module = SelectFromListModule()
        inputs = {
            "prompt": "Choose",
            "options": ["A", "B"]
        }

        with pytest.raises(ModuleExecutionError) as exc_info:
            module.execute(inputs, execution_context)

        assert "stream closed" in str(exc_info.value).lower()

    def test_empty_options_error(self, execution_context):
        """Test error when options list is empty"""
        module = SelectFromListModule()
        inputs = {
            "prompt": "Choose",
            "options": []
        }

        with pytest.raises(ModuleExecutionError) as exc_info:
            module.execute(inputs, execution_context)

        assert "empty" in str(exc_info.value).lower()

    def test_validation_missing_options(self):
        """Test validation fails when options are missing"""
        module = SelectFromListModule()
        inputs = {"prompt": "Choose"}

        is_valid, error = module.validate_inputs(inputs)
        assert not is_valid
        assert "options" in error.lower()


@pytest.mark.unit
class TestConfirmModule:
    """Test ConfirmModule functionality"""

    def test_module_id(self):
        """Test module has correct ID"""
        module = ConfirmModule()
        assert module.module_id == "user.confirm"

    def test_inputs(self):
        """Test module declares correct inputs"""
        module = ConfirmModule()
        input_names = [i.name for i in module.inputs]

        assert "prompt" in input_names
        assert "default" in input_names

    def test_outputs(self):
        """Test module declares correct outputs"""
        module = ConfirmModule()
        output_names = [o.name for o in module.outputs]

        assert "confirmed" in output_names

    @patch('builtins.input', return_value='y')
    def test_confirm_yes(self, mock_input, execution_context):
        """Test confirming with 'y'"""
        module = ConfirmModule()
        inputs = {"prompt": "Continue?"}

        result = module.execute(inputs, execution_context)

        assert result["confirmed"] is True

    @patch('builtins.input', return_value='yes')
    def test_confirm_yes_full(self, mock_input, execution_context):
        """Test confirming with 'yes'"""
        module = ConfirmModule()
        inputs = {"prompt": "Continue?"}

        result = module.execute(inputs, execution_context)

        assert result["confirmed"] is True

    @patch('builtins.input', return_value='n')
    def test_confirm_no(self, mock_input, execution_context):
        """Test declining with 'n'"""
        module = ConfirmModule()
        inputs = {"prompt": "Continue?"}

        result = module.execute(inputs, execution_context)

        assert result["confirmed"] is False

    @patch('builtins.input', return_value='no')
    def test_confirm_no_full(self, mock_input, execution_context):
        """Test declining with 'no'"""
        module = ConfirmModule()
        inputs = {"prompt": "Continue?"}

        result = module.execute(inputs, execution_context)

        assert result["confirmed"] is False

    @patch('builtins.input', return_value='')
    def test_default_true(self, mock_input, execution_context):
        """Test default value of True"""
        module = ConfirmModule()
        inputs = {
            "prompt": "Continue?",
            "default": True
        }

        result = module.execute(inputs, execution_context)

        assert result["confirmed"] is True

    @patch('builtins.input', return_value='')
    def test_default_false(self, mock_input, execution_context):
        """Test default value of False"""
        module = ConfirmModule()
        inputs = {
            "prompt": "Continue?",
            "default": False
        }

        result = module.execute(inputs, execution_context)

        assert result["confirmed"] is False

    @patch('builtins.input', side_effect=['maybe', 'invalid', 'y'])
    def test_invalid_input_retry(self, mock_input, execution_context):
        """Test retry on invalid input"""
        module = ConfirmModule()
        inputs = {"prompt": "Continue?"}

        result = module.execute(inputs, execution_context)

        assert result["confirmed"] is True
        assert mock_input.call_count == 3

    @patch('builtins.input', return_value='Y')
    def test_case_insensitive(self, mock_input, execution_context):
        """Test case-insensitive input"""
        module = ConfirmModule()
        inputs = {"prompt": "Continue?"}

        result = module.execute(inputs, execution_context)

        assert result["confirmed"] is True

    @patch('builtins.input', side_effect=KeyboardInterrupt())
    def test_keyboard_interrupt(self, mock_input, execution_context):
        """Test handling of keyboard interrupt"""
        module = ConfirmModule()
        inputs = {"prompt": "Continue?"}

        with pytest.raises(ModuleExecutionError) as exc_info:
            module.execute(inputs, execution_context)

        assert "interrupted" in str(exc_info.value).lower()

    @patch('builtins.input', side_effect=EOFError())
    def test_eof_error(self, mock_input, execution_context):
        """Test handling of EOF"""
        module = ConfirmModule()
        inputs = {"prompt": "Continue?"}

        with pytest.raises(ModuleExecutionError) as exc_info:
            module.execute(inputs, execution_context)

        assert "stream closed" in str(exc_info.value).lower()

    def test_validation_missing_prompt(self):
        """Test validation fails when prompt is missing"""
        module = ConfirmModule()
        inputs = {}

        is_valid, error = module.validate_inputs(inputs)
        assert not is_valid
        assert "prompt" in error.lower()
