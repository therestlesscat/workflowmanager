"""
Unit tests for workflow control modules
"""

import pytest
from modules.workflow.conditional import ConditionalModule
from modules.workflow.loop import LoopModule
from engine.module_interface import ModuleExecutionError


@pytest.mark.unit
class TestConditionalModule:
    """Test ConditionalModule functionality"""

    def test_module_id(self):
        """Test module has correct ID"""
        module = ConditionalModule()
        assert module.module_id == "workflow.conditional"

    def test_inputs(self):
        """Test module declares correct inputs"""
        module = ConditionalModule()
        input_names = [i.name for i in module.inputs]

        assert "condition_value" in input_names
        assert "operator" in input_names
        assert "compare_value" in input_names

    def test_outputs(self):
        """Test module declares correct outputs"""
        module = ConditionalModule()
        output_names = [o.name for o in module.outputs]

        assert "result" in output_names
        assert "matched" in output_names

    def test_operator_equals_true(self, execution_context):
        """Test equals operator when values match"""
        module = ConditionalModule()
        inputs = {
            "condition_value": "test",
            "operator": "equals",
            "compare_value": "test"
        }

        result = module.execute(inputs, execution_context)

        assert result["result"] is True
        assert result["matched"] == "if"

    def test_operator_equals_false(self, execution_context):
        """Test equals operator when values don't match"""
        module = ConditionalModule()
        inputs = {
            "condition_value": "test",
            "operator": "equals",
            "compare_value": "other"
        }

        result = module.execute(inputs, execution_context)

        assert result["result"] is False
        assert result["matched"] == "else"

    def test_operator_not_equals(self, execution_context):
        """Test not_equals operator"""
        module = ConditionalModule()
        inputs = {
            "condition_value": "test",
            "operator": "not_equals",
            "compare_value": "other"
        }

        result = module.execute(inputs, execution_context)

        assert result["result"] is True
        assert result["matched"] == "if"

    def test_operator_exists_true(self, execution_context):
        """Test exists operator with value present"""
        module = ConditionalModule()
        inputs = {
            "condition_value": "some value",
            "operator": "exists"
        }

        result = module.execute(inputs, execution_context)

        assert result["result"] is True

    def test_operator_exists_false_empty(self, execution_context):
        """Test exists operator with empty string"""
        module = ConditionalModule()
        inputs = {
            "condition_value": "",
            "operator": "exists"
        }

        result = module.execute(inputs, execution_context)

        assert result["result"] is False

    def test_operator_exists_false_none(self, execution_context):
        """Test exists operator with None"""
        module = ConditionalModule()
        inputs = {
            "condition_value": None,
            "operator": "exists"
        }

        result = module.execute(inputs, execution_context)

        assert result["result"] is False

    def test_operator_is_true_boolean(self, execution_context):
        """Test is_true operator with boolean"""
        module = ConditionalModule()
        inputs = {
            "condition_value": True,
            "operator": "is_true"
        }

        result = module.execute(inputs, execution_context)

        assert result["result"] is True

    def test_operator_is_true_string(self, execution_context):
        """Test is_true operator with truthy string"""
        module = ConditionalModule()
        inputs = {
            "condition_value": "yes",
            "operator": "is_true"
        }

        result = module.execute(inputs, execution_context)

        assert result["result"] is True

    def test_operator_is_true_false_string(self, execution_context):
        """Test is_true operator with 'false' string"""
        module = ConditionalModule()
        inputs = {
            "condition_value": "false",
            "operator": "is_true"
        }

        result = module.execute(inputs, execution_context)

        assert result["result"] is False

    def test_operator_is_false(self, execution_context):
        """Test is_false operator"""
        module = ConditionalModule()
        inputs = {
            "condition_value": False,
            "operator": "is_false"
        }

        result = module.execute(inputs, execution_context)

        assert result["result"] is True

    def test_operator_is_false_with_zero(self, execution_context):
        """Test is_false operator with zero"""
        module = ConditionalModule()
        inputs = {
            "condition_value": 0,
            "operator": "is_false"
        }

        result = module.execute(inputs, execution_context)

        assert result["result"] is True

    def test_default_operator(self, execution_context):
        """Test default operator (is_true)"""
        module = ConditionalModule()
        inputs = {
            "condition_value": "something"
        }

        result = module.execute(inputs, execution_context)

        assert result["result"] is True

    def test_validation_missing_condition_value(self):
        """Test validation fails when condition_value is missing"""
        module = ConditionalModule()
        inputs = {}

        is_valid, error = module.validate_inputs(inputs)
        assert not is_valid
        assert "condition_value" in error.lower()


@pytest.mark.unit
class TestLoopModule:
    """Test LoopModule functionality"""

    def test_module_id(self):
        """Test module has correct ID"""
        module = LoopModule()
        assert module.module_id == "workflow.loop"

    def test_inputs(self):
        """Test module declares correct inputs"""
        module = LoopModule()
        input_names = [i.name for i in module.inputs]

        assert "array" in input_names
        assert "item_var_name" in input_names
        assert "index_var_name" in input_names

    def test_outputs(self):
        """Test module declares correct outputs"""
        module = LoopModule()
        output_names = [o.name for o in module.outputs]

        assert "count" in output_names
        assert "array" in output_names

    def test_basic_loop_setup(self, execution_context):
        """Test basic loop setup"""
        module = LoopModule()
        inputs = {
            "array": [1, 2, 3, 4, 5]
        }

        result = module.execute(inputs, execution_context)

        assert result["count"] == 5
        assert result["array"] == [1, 2, 3, 4, 5]

    def test_loop_with_custom_var_names(self, execution_context):
        """Test loop with custom variable names"""
        module = LoopModule()
        inputs = {
            "array": ["a", "b", "c"],
            "item_var_name": "letter",
            "index_var_name": "pos"
        }

        result = module.execute(inputs, execution_context)

        assert result["count"] == 3
        assert result["array"] == ["a", "b", "c"]

    def test_loop_empty_array(self, execution_context):
        """Test loop with empty array"""
        module = LoopModule()
        inputs = {
            "array": []
        }

        result = module.execute(inputs, execution_context)

        assert result["count"] == 0
        assert result["array"] == []

    def test_loop_array_of_objects(self, execution_context):
        """Test loop with array of objects"""
        module = LoopModule()
        inputs = {
            "array": [
                {"name": "Alice", "age": 30},
                {"name": "Bob", "age": 25}
            ]
        }

        result = module.execute(inputs, execution_context)

        assert result["count"] == 2

    def test_loop_non_array_error(self, execution_context):
        """Test error when input is not an array"""
        module = LoopModule()
        inputs = {
            "array": "not an array"
        }

        with pytest.raises(ModuleExecutionError) as exc_info:
            module.execute(inputs, execution_context)

        assert "must be an array" in str(exc_info.value).lower()

    def test_validation_missing_array(self):
        """Test validation fails when array is missing"""
        module = LoopModule()
        inputs = {}

        is_valid, error = module.validate_inputs(inputs)
        assert not is_valid
        assert "array" in error.lower()
