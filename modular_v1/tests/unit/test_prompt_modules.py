"""
Unit tests for prompt/template modules
"""

import pytest
from modules.prompt.template import TemplateModule
from modules.prompt.character_limiter import CharacterLimiterModule
from modules.prompt.join_strings import JoinStringsModule
from engine.module_interface import ModuleExecutionError


@pytest.mark.unit
class TestTemplateModule:
    """Test TemplateModule functionality"""

    def test_module_id(self):
        """Test module has correct ID"""
        module = TemplateModule()
        assert module.module_id == "prompt.template"

    def test_inputs(self):
        """Test module declares correct inputs"""
        module = TemplateModule()
        input_names = [i.name for i in module.inputs]

        assert "template" in input_names
        assert "variables" in input_names

    def test_outputs(self):
        """Test module declares correct outputs"""
        module = TemplateModule()
        output_names = [o.name for o in module.outputs]

        assert "rendered" in output_names

    def test_basic_substitution(self, execution_context):
        """Test basic variable substitution"""
        module = TemplateModule()
        inputs = {
            "template": "Hello {{name}}!",
            "variables": {"name": "World"}
        }

        result = module.execute(inputs, execution_context)

        assert result["rendered"] == "Hello World!"

    def test_multiple_variables(self, execution_context):
        """Test multiple variable substitutions"""
        module = TemplateModule()
        inputs = {
            "template": "{{greeting}} {{name}}, you have {{count}} messages.",
            "variables": {
                "greeting": "Hello",
                "name": "Alice",
                "count": 5
            }
        }

        result = module.execute(inputs, execution_context)

        assert result["rendered"] == "Hello Alice, you have 5 messages."

    def test_number_to_string_conversion(self, execution_context):
        """Test that numbers are converted to strings"""
        module = TemplateModule()
        inputs = {
            "template": "The answer is {{number}}",
            "variables": {"number": 42}
        }

        result = module.execute(inputs, execution_context)

        assert result["rendered"] == "The answer is 42"

    def test_repeated_variable(self, execution_context):
        """Test same variable used multiple times"""
        module = TemplateModule()
        inputs = {
            "template": "{{word}} {{word}} {{word}}",
            "variables": {"word": "hello"}
        }

        result = module.execute(inputs, execution_context)

        assert result["rendered"] == "hello hello hello"

    def test_no_variables(self, execution_context):
        """Test template with no variables"""
        module = TemplateModule()
        inputs = {
            "template": "Static text",
            "variables": {}
        }

        result = module.execute(inputs, execution_context)

        assert result["rendered"] == "Static text"

    def test_missing_variable_warning(self, execution_context):
        """Test warning when variable is missing"""
        module = TemplateModule()
        inputs = {
            "template": "Hello {{name}}!",
            "variables": {}
        }

        result = module.execute(inputs, execution_context)

        # Template should still render with placeholder intact
        assert "{{name}}" in result["rendered"]

    def test_empty_template(self, execution_context):
        """Test empty template"""
        module = TemplateModule()
        inputs = {
            "template": "",
            "variables": {"foo": "bar"}
        }

        result = module.execute(inputs, execution_context)

        assert result["rendered"] == ""

    def test_validation_missing_template(self):
        """Test validation fails when template is missing"""
        module = TemplateModule()
        inputs = {"variables": {}}

        is_valid, error = module.validate_inputs(inputs)
        assert not is_valid
        assert "template" in error.lower()

    def test_validation_missing_variables(self):
        """Test validation fails when variables are missing"""
        module = TemplateModule()
        inputs = {"template": "Hello"}

        is_valid, error = module.validate_inputs(inputs)
        assert not is_valid
        assert "variables" in error.lower()


@pytest.mark.unit
class TestCharacterLimiterModule:
    """Test CharacterLimiterModule functionality"""

    def test_module_id(self):
        """Test module has correct ID"""
        module = CharacterLimiterModule()
        assert module.module_id == "prompt.character_limiter"

    def test_inputs(self):
        """Test module declares correct inputs"""
        module = CharacterLimiterModule()
        input_names = [i.name for i in module.inputs]

        assert "text" in input_names
        assert "max_chars" in input_names
        assert "suffix" in input_names

    def test_outputs(self):
        """Test module declares correct outputs"""
        module = CharacterLimiterModule()
        output_names = [o.name for o in module.outputs]

        assert "limited_text" in output_names
        assert "was_truncated" in output_names
        assert "original_length" in output_names

    def test_no_truncation_needed(self, execution_context):
        """Test when text is within limit"""
        module = CharacterLimiterModule()
        inputs = {
            "text": "Hello World",
            "max_chars": 20
        }

        result = module.execute(inputs, execution_context)

        assert result["limited_text"] == "Hello World"
        assert result["was_truncated"] is False
        assert result["original_length"] == 11

    def test_basic_truncation(self, execution_context):
        """Test basic truncation"""
        module = CharacterLimiterModule()
        inputs = {
            "text": "This is a very long text that needs to be truncated",
            "max_chars": 20
        }

        result = module.execute(inputs, execution_context)

        assert len(result["limited_text"]) == 20
        assert result["limited_text"].endswith("...")
        assert result["was_truncated"] is True
        assert result["original_length"] == 51

    def test_custom_suffix(self, execution_context):
        """Test custom truncation suffix"""
        module = CharacterLimiterModule()
        inputs = {
            "text": "This is a very long text",
            "max_chars": 15,
            "suffix": " [...]"
        }

        result = module.execute(inputs, execution_context)

        assert result["limited_text"].endswith(" [...]")
        assert len(result["limited_text"]) == 15

    def test_exact_length(self, execution_context):
        """Test when text is exactly max_chars"""
        module = CharacterLimiterModule()
        inputs = {
            "text": "12345",
            "max_chars": 5
        }

        result = module.execute(inputs, execution_context)

        assert result["limited_text"] == "12345"
        assert result["was_truncated"] is False

    def test_empty_text(self, execution_context):
        """Test empty text"""
        module = CharacterLimiterModule()
        inputs = {
            "text": "",
            "max_chars": 10
        }

        result = module.execute(inputs, execution_context)

        assert result["limited_text"] == ""
        assert result["was_truncated"] is False
        assert result["original_length"] == 0

    def test_validation_missing_text(self):
        """Test validation fails when text is missing"""
        module = CharacterLimiterModule()
        inputs = {"max_chars": 10}

        is_valid, error = module.validate_inputs(inputs)
        assert not is_valid
        assert "text" in error.lower()

    def test_validation_missing_max_chars(self):
        """Test validation fails when max_chars is missing"""
        module = CharacterLimiterModule()
        inputs = {"text": "Hello"}

        is_valid, error = module.validate_inputs(inputs)
        assert not is_valid
        assert "max_chars" in error.lower()


@pytest.mark.unit
class TestJoinStringsModule:
    """Test JoinStringsModule functionality"""

    def test_module_id(self):
        """Test module has correct ID"""
        module = JoinStringsModule()
        assert module.module_id == "prompt.join_strings"

    def test_inputs(self):
        """Test module declares correct inputs"""
        module = JoinStringsModule()
        input_names = [i.name for i in module.inputs]

        assert "strings" in input_names
        assert "separator" in input_names
        assert "prefix" in input_names
        assert "suffix" in input_names

    def test_outputs(self):
        """Test module declares correct outputs"""
        module = JoinStringsModule()
        output_names = [o.name for o in module.outputs]

        assert "joined" in output_names
        assert "count" in output_names

    def test_basic_join(self, execution_context):
        """Test basic string joining"""
        module = JoinStringsModule()
        inputs = {
            "strings": ["apple", "banana", "cherry"]
        }

        result = module.execute(inputs, execution_context)

        assert result["joined"] == "apple, banana, cherry"
        assert result["count"] == 3

    def test_custom_separator(self, execution_context):
        """Test custom separator"""
        module = JoinStringsModule()
        inputs = {
            "strings": ["one", "two", "three"],
            "separator": " | "
        }

        result = module.execute(inputs, execution_context)

        assert result["joined"] == "one | two | three"

    def test_with_prefix_suffix(self, execution_context):
        """Test with prefix and suffix"""
        module = JoinStringsModule()
        inputs = {
            "strings": ["a", "b", "c"],
            "separator": ", ",
            "prefix": "Items: ",
            "suffix": "."
        }

        result = module.execute(inputs, execution_context)

        assert result["joined"] == "Items: a, b, c."

    def test_single_string(self, execution_context):
        """Test joining single string"""
        module = JoinStringsModule()
        inputs = {
            "strings": ["only"]
        }

        result = module.execute(inputs, execution_context)

        assert result["joined"] == "only"
        assert result["count"] == 1

    def test_empty_array(self, execution_context):
        """Test joining empty array"""
        module = JoinStringsModule()
        inputs = {
            "strings": []
        }

        result = module.execute(inputs, execution_context)

        assert result["joined"] == ""
        assert result["count"] == 0

    def test_numbers_converted_to_strings(self, execution_context):
        """Test that numbers are converted to strings"""
        module = JoinStringsModule()
        inputs = {
            "strings": [1, 2, 3, 4],
            "separator": "-"
        }

        result = module.execute(inputs, execution_context)

        assert result["joined"] == "1-2-3-4"

    def test_mixed_types(self, execution_context):
        """Test joining mixed types"""
        module = JoinStringsModule()
        inputs = {
            "strings": ["text", 42, True, None],
            "separator": ", "
        }

        result = module.execute(inputs, execution_context)

        assert result["joined"] == "text, 42, True, None"

    def test_empty_separator(self, execution_context):
        """Test with empty separator"""
        module = JoinStringsModule()
        inputs = {
            "strings": ["a", "b", "c"],
            "separator": ""
        }

        result = module.execute(inputs, execution_context)

        assert result["joined"] == "abc"

    def test_validation_missing_strings(self):
        """Test validation fails when strings are missing"""
        module = JoinStringsModule()
        inputs = {}

        is_valid, error = module.validate_inputs(inputs)
        assert not is_valid
        assert "strings" in error.lower()
