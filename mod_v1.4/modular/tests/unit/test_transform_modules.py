"""
Unit tests for transform modules
"""

import pytest
from modules.transform.extract_keys import ExtractKeysModule
from modules.transform.filter_array import FilterArrayModule
from modules.transform.map_fields import MapFieldsModule
from engine.module_interface import ModuleExecutionError


@pytest.mark.unit
class TestExtractKeysModule:
    """Test ExtractKeysModule functionality"""

    def test_module_id(self):
        """Test module has correct ID"""
        module = ExtractKeysModule()
        assert module.module_id == "transform.extract_keys"

    def test_inputs(self):
        """Test module declares correct inputs"""
        module = ExtractKeysModule()
        input_names = [i.name for i in module.inputs]

        assert "source" in input_names
        assert "keys" in input_names
        assert "allow_missing" in input_names

    def test_outputs(self):
        """Test module declares correct outputs"""
        module = ExtractKeysModule()
        output_names = [o.name for o in module.outputs]

        assert "result" in output_names
        assert "missing_keys" in output_names

    def test_basic_extraction(self, execution_context):
        """Test basic key extraction"""
        module = ExtractKeysModule()
        inputs = {
            "source": {"name": "John", "age": 30, "city": "NYC", "country": "USA"},
            "keys": ["name", "age"]
        }

        result = module.execute(inputs, execution_context)

        assert result["result"] == {"name": "John", "age": 30}
        assert result["missing_keys"] == []

    def test_missing_keys_allowed(self, execution_context):
        """Test extraction with missing keys allowed"""
        module = ExtractKeysModule()
        inputs = {
            "source": {"name": "John", "age": 30},
            "keys": ["name", "email", "phone"],
            "allow_missing": True
        }

        result = module.execute(inputs, execution_context)

        assert result["result"] == {"name": "John"}
        assert "email" in result["missing_keys"]
        assert "phone" in result["missing_keys"]

    def test_missing_keys_not_allowed(self, execution_context):
        """Test error when missing keys not allowed"""
        module = ExtractKeysModule()
        inputs = {
            "source": {"name": "John"},
            "keys": ["name", "email"],
            "allow_missing": False
        }

        with pytest.raises(ModuleExecutionError) as exc_info:
            module.execute(inputs, execution_context)

        assert "not found" in str(exc_info.value).lower()

    def test_all_keys_present(self, execution_context):
        """Test when all keys are present"""
        module = ExtractKeysModule()
        inputs = {
            "source": {"a": 1, "b": 2, "c": 3},
            "keys": ["a", "b", "c"]
        }

        result = module.execute(inputs, execution_context)

        assert result["result"] == {"a": 1, "b": 2, "c": 3}
        assert result["missing_keys"] == []

    def test_empty_keys_list(self, execution_context):
        """Test extraction with empty keys list"""
        module = ExtractKeysModule()
        inputs = {
            "source": {"a": 1, "b": 2},
            "keys": []
        }

        result = module.execute(inputs, execution_context)

        assert result["result"] == {}
        assert result["missing_keys"] == []

    def test_validation_missing_source(self):
        """Test validation fails when source is missing"""
        module = ExtractKeysModule()
        inputs = {"keys": ["name"]}

        is_valid, error = module.validate_inputs(inputs)
        assert not is_valid
        assert "source" in error.lower()


@pytest.mark.unit
class TestFilterArrayModule:
    """Test FilterArrayModule functionality"""

    def test_module_id(self):
        """Test module has correct ID"""
        module = FilterArrayModule()
        assert module.module_id == "transform.filter_array"

    def test_inputs(self):
        """Test module declares correct inputs"""
        module = FilterArrayModule()
        input_names = [i.name for i in module.inputs]

        assert "array" in input_names
        assert "field" in input_names
        assert "value" in input_names
        assert "operator" in input_names

    def test_outputs(self):
        """Test module declares correct outputs"""
        module = FilterArrayModule()
        output_names = [o.name for o in module.outputs]

        assert "result" in output_names
        assert "count" in output_names

    def test_filter_equals(self, execution_context):
        """Test filtering with equals operator"""
        module = FilterArrayModule()
        inputs = {
            "array": [
                {"name": "Alice", "age": 30},
                {"name": "Bob", "age": 25},
                {"name": "Charlie", "age": 30}
            ],
            "field": "age",
            "value": "30",
            "operator": "equals"
        }

        result = module.execute(inputs, execution_context)

        assert result["count"] == 2
        assert len(result["result"]) == 2
        assert result["result"][0]["name"] == "Alice"
        assert result["result"][1]["name"] == "Charlie"

    def test_filter_not_equals(self, execution_context):
        """Test filtering with not_equals operator"""
        module = FilterArrayModule()
        inputs = {
            "array": [
                {"status": "active"},
                {"status": "inactive"},
                {"status": "active"}
            ],
            "field": "status",
            "value": "active",
            "operator": "not_equals"
        }

        result = module.execute(inputs, execution_context)

        assert result["count"] == 1
        assert result["result"][0]["status"] == "inactive"

    def test_filter_contains(self, execution_context):
        """Test filtering with contains operator"""
        module = FilterArrayModule()
        inputs = {
            "array": [
                {"email": "alice@example.com"},
                {"email": "bob@test.com"},
                {"email": "charlie@example.com"}
            ],
            "field": "email",
            "value": "example",
            "operator": "contains"
        }

        result = module.execute(inputs, execution_context)

        assert result["count"] == 2

    def test_filter_primitive_array(self, execution_context):
        """Test filtering primitive array without field"""
        module = FilterArrayModule()
        inputs = {
            "array": ["apple", "banana", "apricot", "cherry"],
            "value": "ap",
            "operator": "contains"
        }

        result = module.execute(inputs, execution_context)

        assert result["count"] == 2
        assert "apple" in result["result"]
        assert "apricot" in result["result"]

    def test_filter_no_matches(self, execution_context):
        """Test filtering with no matches"""
        module = FilterArrayModule()
        inputs = {
            "array": [{"type": "A"}, {"type": "B"}],
            "field": "type",
            "value": "C",
            "operator": "equals"
        }

        result = module.execute(inputs, execution_context)

        assert result["count"] == 0
        assert result["result"] == []

    def test_filter_empty_array(self, execution_context):
        """Test filtering empty array"""
        module = FilterArrayModule()
        inputs = {
            "array": [],
            "field": "name",
            "value": "test",
            "operator": "equals"
        }

        result = module.execute(inputs, execution_context)

        assert result["count"] == 0
        assert result["result"] == []

    def test_validation_missing_array(self):
        """Test validation fails when array is missing"""
        module = FilterArrayModule()
        inputs = {"value": "test"}

        is_valid, error = module.validate_inputs(inputs)
        assert not is_valid
        assert "array" in error.lower()


@pytest.mark.unit
class TestMapFieldsModule:
    """Test MapFieldsModule functionality"""

    def test_module_id(self):
        """Test module has correct ID"""
        module = MapFieldsModule()
        assert module.module_id == "transform.map_fields"

    def test_inputs(self):
        """Test module declares correct inputs"""
        module = MapFieldsModule()
        input_names = [i.name for i in module.inputs]

        assert "source" in input_names
        assert "mapping" in input_names
        assert "keep_unmapped" in input_names

    def test_outputs(self):
        """Test module declares correct outputs"""
        module = MapFieldsModule()
        output_names = [o.name for o in module.outputs]

        assert "result" in output_names

    def test_basic_mapping(self, execution_context):
        """Test basic field mapping"""
        module = MapFieldsModule()
        inputs = {
            "source": {"firstName": "John", "lastName": "Doe", "userAge": 30},
            "mapping": {
                "firstName": "first_name",
                "lastName": "last_name",
                "userAge": "age"
            }
        }

        result = module.execute(inputs, execution_context)

        assert result["result"] == {
            "first_name": "John",
            "last_name": "Doe",
            "age": 30
        }

    def test_partial_mapping(self, execution_context):
        """Test mapping only some fields"""
        module = MapFieldsModule()
        inputs = {
            "source": {"name": "Alice", "age": 25, "city": "NYC"},
            "mapping": {"name": "full_name"},
            "keep_unmapped": False
        }

        result = module.execute(inputs, execution_context)

        assert result["result"] == {"full_name": "Alice"}
        assert "age" not in result["result"]
        assert "city" not in result["result"]

    def test_mapping_with_keep_unmapped(self, execution_context):
        """Test mapping while keeping unmapped fields"""
        module = MapFieldsModule()
        inputs = {
            "source": {"name": "Bob", "age": 30, "city": "LA"},
            "mapping": {"name": "full_name"},
            "keep_unmapped": True
        }

        result = module.execute(inputs, execution_context)

        assert result["result"]["full_name"] == "Bob"
        assert result["result"]["age"] == 30
        assert result["result"]["city"] == "LA"

    def test_mapping_missing_source_fields(self, execution_context):
        """Test mapping when source doesn't have all mapped fields"""
        module = MapFieldsModule()
        inputs = {
            "source": {"name": "Charlie"},
            "mapping": {"name": "full_name", "email": "email_address"}
        }

        result = module.execute(inputs, execution_context)

        assert result["result"] == {"full_name": "Charlie"}
        assert "email_address" not in result["result"]

    def test_empty_mapping(self, execution_context):
        """Test with empty mapping"""
        module = MapFieldsModule()
        inputs = {
            "source": {"a": 1, "b": 2},
            "mapping": {}
        }

        result = module.execute(inputs, execution_context)

        assert result["result"] == {}

    def test_validation_missing_source(self):
        """Test validation fails when source is missing"""
        module = MapFieldsModule()
        inputs = {"mapping": {}}

        is_valid, error = module.validate_inputs(inputs)
        assert not is_valid
        assert "source" in error.lower()

    def test_validation_missing_mapping(self):
        """Test validation fails when mapping is missing"""
        module = MapFieldsModule()
        inputs = {"source": {}}

        is_valid, error = module.validate_inputs(inputs)
        assert not is_valid
        assert "mapping" in error.lower()
