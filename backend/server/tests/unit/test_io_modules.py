"""
Unit tests for I/O modules
"""

import pytest
import os
import json
from backend.workflow_engine.modules.io.save_json import SaveJSONModule
from backend.workflow_engine.modules.io.load_json import LoadJSONModule


@pytest.mark.unit
class TestSaveJSONModule:
    """Test SaveJSONModule functionality"""

    def test_module_id(self):
        """Test module has correct ID"""
        module = SaveJSONModule()
        assert module.module_id == "io.save_json"

    def test_inputs(self):
        """Test module declares correct inputs"""
        module = SaveJSONModule()
        input_names = [i.name for i in module.inputs]

        assert "data" in input_names
        assert "file_path" in input_names
        assert "indent" in input_names
        assert "ensure_ascii" in input_names

    def test_outputs(self):
        """Test module declares correct outputs"""
        module = SaveJSONModule()
        output_names = [o.name for o in module.outputs]

        assert "file_path" in output_names
        assert "success" in output_names

    def test_save_json_basic(self, execution_context, temp_dir):
        """Test saving JSON file"""
        module = SaveJSONModule()
        file_path = os.path.join(temp_dir, "test.json")
        test_data = {"key": "value", "number": 42}

        inputs = {
            "data": test_data,
            "file_path": file_path
        }

        result = module.execute(inputs, execution_context)

        assert result["success"] is True
        assert result["file_path"] == file_path
        assert os.path.exists(file_path)

        # Verify file contents
        with open(file_path, 'r') as f:
            loaded = json.load(f)
        assert loaded == test_data

    def test_save_json_creates_directory(self, execution_context, temp_dir):
        """Test that save_json creates parent directories"""
        module = SaveJSONModule()
        file_path = os.path.join(temp_dir, "subdir", "nested", "test.json")
        test_data = {"nested": True}

        inputs = {
            "data": test_data,
            "file_path": file_path
        }

        result = module.execute(inputs, execution_context)

        assert result["success"] is True
        assert os.path.exists(file_path)

    def test_save_json_custom_indent(self, execution_context, temp_dir):
        """Test saving with custom indentation"""
        module = SaveJSONModule()
        file_path = os.path.join(temp_dir, "test.json")
        test_data = {"key": "value"}

        inputs = {
            "data": test_data,
            "file_path": file_path,
            "indent": 4
        }

        module.execute(inputs, execution_context)

        # Check indentation in file
        with open(file_path, 'r') as f:
            content = f.read()
        assert "    " in content  # 4-space indent

    def test_save_json_with_unicode(self, execution_context, temp_dir):
        """Test saving data with unicode characters"""
        module = SaveJSONModule()
        file_path = os.path.join(temp_dir, "test.json")
        test_data = {"emoji": "🎉", "chinese": "你好"}

        inputs = {
            "data": test_data,
            "file_path": file_path,
            "ensure_ascii": False
        }

        module.execute(inputs, execution_context)

        with open(file_path, 'r', encoding='utf-8') as f:
            content = f.read()
        assert "🎉" in content  # Unicode preserved
        assert "你好" in content

    def test_save_json_non_serializable(self, execution_context, temp_dir):
        """Test error on non-JSON-serializable data"""
        module = SaveJSONModule()
        file_path = os.path.join(temp_dir, "test.json")

        # Function is not JSON-serializable
        inputs = {
            "data": {"func": lambda x: x},
            "file_path": file_path
        }

        with pytest.raises(Exception):  # Should raise ModuleExecutionError
            module.execute(inputs, execution_context)

    def test_validation_missing_data(self):
        """Test validation fails when data is missing"""
        module = SaveJSONModule()
        inputs = {"file_path": "/tmp/test.json"}

        is_valid, error = module.validate_inputs(inputs)
        assert not is_valid
        assert "data" in error.lower()

    def test_validation_missing_file_path(self):
        """Test validation fails when file_path is missing"""
        module = SaveJSONModule()
        inputs = {"data": {}}

        is_valid, error = module.validate_inputs(inputs)
        assert not is_valid
        assert "file_path" in error.lower()


@pytest.mark.unit
class TestLoadJSONModule:
    """Test LoadJSONModule functionality"""

    def test_module_id(self):
        """Test module has correct ID"""
        module = LoadJSONModule()
        assert module.module_id == "io.load_json"

    def test_inputs(self):
        """Test module declares correct inputs"""
        module = LoadJSONModule()
        input_names = [i.name for i in module.inputs]

        assert "file_path" in input_names
        assert "default" in input_names
        assert "required" in input_names

    def test_outputs(self):
        """Test module declares correct outputs"""
        module = LoadJSONModule()
        output_names = [o.name for o in module.outputs]

        assert "data" in output_names
        assert "file_exists" in output_names

    def test_load_json_existing_file(self, execution_context, temp_dir):
        """Test loading existing JSON file"""
        # Create test file
        file_path = os.path.join(temp_dir, "test.json")
        test_data = {"key": "value", "number": 42}
        with open(file_path, 'w') as f:
            json.dump(test_data, f)

        module = LoadJSONModule()
        inputs = {"file_path": file_path}

        result = module.execute(inputs, execution_context)

        assert result["file_exists"] is True
        assert result["data"] == test_data

    def test_load_json_missing_file_with_default(self, execution_context, temp_dir):
        """Test loading non-existent file with default value"""
        file_path = os.path.join(temp_dir, "nonexistent.json")
        default_data = {"default": True}

        module = LoadJSONModule()
        inputs = {
            "file_path": file_path,
            "default": default_data,
            "required": False
        }

        result = module.execute(inputs, execution_context)

        assert result["file_exists"] is False
        assert result["data"] == default_data

    def test_load_json_missing_file_required(self, execution_context, temp_dir):
        """Test error when required file is missing"""
        file_path = os.path.join(temp_dir, "nonexistent.json")

        module = LoadJSONModule()
        inputs = {
            "file_path": file_path,
            "required": True
        }

        with pytest.raises(Exception):  # Should raise ModuleExecutionError
            module.execute(inputs, execution_context)

    def test_load_json_invalid_json(self, execution_context, temp_dir):
        """Test error on invalid JSON"""
        file_path = os.path.join(temp_dir, "invalid.json")
        with open(file_path, 'w') as f:
            f.write("{invalid json}")

        module = LoadJSONModule()
        inputs = {"file_path": file_path}

        with pytest.raises(Exception):  # Should raise ModuleExecutionError
            module.execute(inputs, execution_context)

    def test_load_json_with_unicode(self, execution_context, temp_dir):
        """Test loading file with unicode"""
        file_path = os.path.join(temp_dir, "unicode.json")
        test_data = {"emoji": "🎉", "chinese": "你好"}
        with open(file_path, 'w', encoding='utf-8') as f:
            json.dump(test_data, f, ensure_ascii=False)

        module = LoadJSONModule()
        inputs = {"file_path": file_path}

        result = module.execute(inputs, execution_context)

        assert result["data"]["emoji"] == "🎉"
        assert result["data"]["chinese"] == "你好"

    def test_validation_missing_file_path(self):
        """Test validation fails when file_path is missing"""
        module = LoadJSONModule()
        inputs = {}

        is_valid, error = module.validate_inputs(inputs)
        assert not is_valid
        assert "file_path" in error.lower()
