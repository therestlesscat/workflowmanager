"""
Unit tests for BaseStep core methods.

Tests individual methods in isolation:
- resolve_reference()
- _get_nested_value()
- _set_nested_value()
- construct_step_output()
- _validate_output_against_contract()
"""

import pytest
import json
import os
import tempfile
import shutil
from unittest.mock import Mock
from steps.base_step import BaseStep


class ConcreteStep(BaseStep):
    """Concrete implementation of BaseStep for testing."""

    def execute(self) -> bool:
        """Simple execute implementation."""
        return True


class TestBaseStepReferenceResolution:
    """Test BaseStep.resolve_reference() method."""

    @pytest.fixture
    def base_step(self):
        """Create a BaseStep instance for testing."""
        temp_dir = tempfile.mkdtemp()
        ws_folder = os.path.join(temp_dir, 'ws')
        os.makedirs(ws_folder)

        # Create mock step outputs
        step1_output = {
            'final_output': {
                'user_inputs': {
                    'duration': {'value': 30, 'sentences_per_paragraph': 3},
                    'tone': 'casual'
                },
                'selected_idea': 'Test idea'
            }
        }

        with open(os.path.join(ws_folder, 'step_step1_output.json'), 'w') as f:
            json.dump(step1_output, f)

        step = ConcreteStep(
            step_id='step2',
            step_config={'output_contract': {'final_output': {'type': 'object', 'properties': {}, 'required': []}}},
            workflow={'steps': []},
            user_inputs={},
            step_outputs_cache={},
            ws_folder=ws_folder,
            project_folder=temp_dir,
            ai_provider=Mock(),
            logger=Mock()
        )

        yield step, temp_dir

        shutil.rmtree(temp_dir, ignore_errors=True)

    def test_resolve_reference_shorthand_format(self, base_step):
        """Test resolving reference in shorthand format: 'step1.path.to.value'"""
        step, _ = base_step

        ref_spec = {'$ref': 'step1.final_output.user_inputs.duration'}
        result = step.resolve_reference(ref_spec)

        assert result == {'value': 30, 'sentences_per_paragraph': 3}

    def test_resolve_reference_structured_format(self, base_step):
        """Test resolving reference in structured format with step and path."""
        step, _ = base_step

        ref_spec = {
            '$ref': {
                'step': 'step1',
                'path': 'final_output.user_inputs.tone'
            }
        }
        result = step.resolve_reference(ref_spec)

        assert result == 'casual'

    def test_resolve_reference_nested_object(self, base_step):
        """Test resolving reference to nested object."""
        step, _ = base_step

        ref_spec = {'$ref': 'step1.final_output.user_inputs'}
        result = step.resolve_reference(ref_spec)

        assert 'duration' in result
        assert 'tone' in result

    def test_resolve_reference_invalid_path(self, base_step):
        """Test that invalid path raises ValueError."""
        step, _ = base_step

        ref_spec = {'$ref': 'step1.final_output.nonexistent.path'}

        with pytest.raises(ValueError, match="not found at key"):
            step.resolve_reference(ref_spec)

    def test_resolve_reference_missing_step(self, base_step):
        """Test that missing step raises ValueError."""
        step, _ = base_step

        ref_spec = {'$ref': 'step999.final_output'}

        with pytest.raises(ValueError, match="Cannot find output for step"):
            step.resolve_reference(ref_spec)


class TestBaseStepNestedValue:
    """Test BaseStep._get_nested_value() and _set_nested_value() methods."""

    @pytest.fixture
    def base_step(self):
        """Create a BaseStep instance for testing."""
        temp_dir = tempfile.mkdtemp()
        ws_folder = os.path.join(temp_dir, 'ws')
        os.makedirs(ws_folder)

        step = ConcreteStep(
            step_id='test',
            step_config={'output_contract': {'final_output': {'type': 'object', 'properties': {}, 'required': []}}},
            workflow={'steps': []},
            user_inputs={},
            step_outputs_cache={},
            ws_folder=ws_folder,
            project_folder=temp_dir,
            ai_provider=Mock(),
            logger=Mock()
        )

        yield step, temp_dir

        shutil.rmtree(temp_dir, ignore_errors=True)

    def test_get_nested_value_simple_path(self, base_step):
        """Test getting value with simple path: 'key'"""
        step, _ = base_step

        data = {'name': 'John', 'age': 30}
        result = step._get_nested_value(data, 'name')

        assert result == 'John'

    def test_get_nested_value_nested_path(self, base_step):
        """Test getting value with nested path: 'user.profile.name'"""
        step, _ = base_step

        data = {
            'user': {
                'profile': {
                    'name': 'Alice',
                    'email': 'alice@example.com'
                }
            }
        }
        result = step._get_nested_value(data, 'user.profile.name')

        assert result == 'Alice'

    def test_get_nested_value_array_bracket_notation(self, base_step):
        """Test getting value with array bracket notation: 'items[0].name'"""
        step, _ = base_step

        data = {
            'items': [
                {'name': 'First', 'id': 1},
                {'name': 'Second', 'id': 2}
            ]
        }
        result = step._get_nested_value(data, 'items[0].name')

        assert result == 'First'

    def test_get_nested_value_array_index_out_of_range(self, base_step):
        """Test that array index out of range raises ValueError."""
        step, _ = base_step

        data = {'items': [1, 2, 3]}

        with pytest.raises(ValueError, match="Array index .* out of range"):
            step._get_nested_value(data, 'items[10]')

    def test_get_nested_value_missing_key(self, base_step):
        """Test that missing key raises ValueError."""
        step, _ = base_step

        data = {'foo': 'bar'}

        with pytest.raises(ValueError, match="not found at key"):
            step._get_nested_value(data, 'missing.key')

    def test_set_nested_value_simple_path(self, base_step):
        """Test setting value with simple path."""
        step, _ = base_step

        data = {}
        step._set_nested_value(data, 'name', 'John')

        assert data == {'name': 'John'}

    def test_set_nested_value_nested_path(self, base_step):
        """Test setting value with nested path."""
        step, _ = base_step

        data = {}
        step._set_nested_value(data, 'user.profile.name', 'Alice')

        assert data == {
            'user': {
                'profile': {
                    'name': 'Alice'
                }
            }
        }

    def test_set_nested_value_overwrite_existing(self, base_step):
        """Test setting value overwrites existing value."""
        step, _ = base_step

        data = {'user': {'name': 'Old'}}
        step._set_nested_value(data, 'user.name', 'New')

        assert data['user']['name'] == 'New'


class TestBaseStepOutputConstruction:
    """Test BaseStep.construct_step_output() method."""

    @pytest.fixture
    def base_step_with_output_config(self):
        """Create a BaseStep instance with output_contract and output_mapping."""
        temp_dir = tempfile.mkdtemp()
        ws_folder = os.path.join(temp_dir, 'ws')
        os.makedirs(ws_folder)

        step_config = {
            'output_contract': {
                'final_output': {
                    'type': 'object',
                    'properties': {
                        'selected_tone': {'type': 'string'},
                        'user_duration': {'type': 'object'}
                    },
                    'required': ['selected_tone', 'user_duration']
                }
            },
            'output_mapping': {
                'selected_tone': 'tone',
                'user_duration': 'duration'
            }
        }

        user_inputs = {
            'tone': 'casual',
            'duration': {'value': 30}
        }

        step = ConcreteStep(
            step_id='test',
            step_config=step_config,
            workflow={'steps': []},
            user_inputs=user_inputs,
            step_outputs_cache={},
            ws_folder=ws_folder,
            project_folder=temp_dir,
            ai_provider=Mock(),
            logger=Mock()
        )

        yield step, temp_dir

        shutil.rmtree(temp_dir, ignore_errors=True)

    def test_construct_step_output_with_valid_data(self, base_step_with_output_config):
        """Test constructing output with valid data from user_inputs."""
        step, _ = base_step_with_output_config

        output = step.construct_step_output()

        assert 'final_output' in output
        assert output['final_output']['selected_tone'] == 'casual'
        assert output['final_output']['user_duration'] == {'value': 30}

    def test_construct_step_output_skip_validation(self, base_step_with_output_config):
        """Test constructing output with skip_validation=True."""
        step, _ = base_step_with_output_config

        # Remove a required field
        del step.user_inputs['tone']

        # Should not raise error with skip_validation=True
        output = step.construct_step_output(skip_validation=True)

        assert 'final_output' in output

    def test_construct_step_output_missing_required_field(self, base_step_with_output_config):
        """Test that missing required field raises ValueError."""
        step, _ = base_step_with_output_config

        # Remove a required field
        del step.user_inputs['tone']

        with pytest.raises(ValueError, match="Missing required field"):
            step.construct_step_output()


class TestBaseStepOutputValidation:
    """Test BaseStep._validate_output_against_contract() method."""

    @pytest.fixture
    def base_step(self):
        """Create a BaseStep instance for testing."""
        temp_dir = tempfile.mkdtemp()
        ws_folder = os.path.join(temp_dir, 'ws')
        os.makedirs(ws_folder)

        step = ConcreteStep(
            step_id='test',
            step_config={'output_contract': {'final_output': {'type': 'object', 'properties': {}, 'required': []}}},
            workflow={'steps': []},
            user_inputs={},
            step_outputs_cache={},
            ws_folder=ws_folder,
            project_folder=temp_dir,
            ai_provider=Mock(),
            logger=Mock()
        )

        yield step, temp_dir

        shutil.rmtree(temp_dir, ignore_errors=True)

    def test_validate_output_with_all_required_fields(self, base_step):
        """Test validation passes with all required fields present."""
        step, _ = base_step

        contract = {
            'type': 'object',
            'properties': {
                'name': {'type': 'string'},
                'age': {'type': 'number'}
            },
            'required': ['name', 'age']
        }

        output = {'name': 'John', 'age': 30}

        # Should not raise
        step._validate_output_against_contract(output, contract)

    def test_validate_output_missing_required_field(self, base_step):
        """Test validation fails with missing required field."""
        step, _ = base_step

        contract = {
            'type': 'object',
            'properties': {
                'name': {'type': 'string'},
                'age': {'type': 'number'}
            },
            'required': ['name', 'age']
        }

        output = {'name': 'John'}  # Missing 'age'

        with pytest.raises(ValueError, match="Missing required field: age"):
            step._validate_output_against_contract(output, contract)

    def test_validate_output_nested_object(self, base_step):
        """Test validation with nested object requirements."""
        step, _ = base_step

        contract = {
            'type': 'object',
            'properties': {
                'user': {
                    'type': 'object',
                    'properties': {
                        'name': {'type': 'string'},
                        'email': {'type': 'string'}
                    },
                    'required': ['name', 'email']
                }
            },
            'required': ['user']
        }

        output = {
            'user': {
                'name': 'Alice',
                'email': 'alice@example.com'
            }
        }

        # Should not raise
        step._validate_output_against_contract(output, contract)

    def test_validate_output_nested_object_missing_field(self, base_step):
        """Test validation fails with missing nested required field."""
        step, _ = base_step

        contract = {
            'type': 'object',
            'properties': {
                'user': {
                    'type': 'object',
                    'properties': {
                        'name': {'type': 'string'},
                        'email': {'type': 'string'}
                    },
                    'required': ['name', 'email']
                }
            },
            'required': ['user']
        }

        output = {
            'user': {
                'name': 'Alice'
                # Missing 'email'
            }
        }

        with pytest.raises(ValueError, match="Missing required field: email"):
            step._validate_output_against_contract(output, contract)


class TestBaseStepFileOperations:
    """Test BaseStep file I/O methods."""

    @pytest.fixture
    def base_step(self):
        """Create a BaseStep instance for testing."""
        temp_dir = tempfile.mkdtemp()
        ws_folder = os.path.join(temp_dir, 'ws')
        os.makedirs(ws_folder)

        step = ConcreteStep(
            step_id='test',
            step_config={'output_contract': {'final_output': {'type': 'object', 'properties': {}, 'required': []}}},
            workflow={'steps': []},
            user_inputs={},
            step_outputs_cache={},
            ws_folder=ws_folder,
            project_folder=temp_dir,
            ai_provider=Mock(),
            logger=Mock()
        )

        yield step, temp_dir

        shutil.rmtree(temp_dir, ignore_errors=True)

    def test_save_and_load_step_output(self, base_step):
        """Test saving and loading step output."""
        step, _ = base_step

        output_data = {
            'final_output': {
                'result': 'test data',
                'count': 42
            }
        }

        # Save
        step.save_step_output(output_data, clear_cache=True)

        # Load
        loaded = step.load_step_output('test')

        assert loaded == output_data

    def test_load_step_output_uses_cache(self, base_step):
        """Test that load_step_output uses cache when available."""
        step, _ = base_step

        cached_data = {'final_output': {'cached': True}}
        step.step_outputs_cache['test'] = cached_data

        # Should return cached data without reading file
        result = step.load_step_output('test')

        assert result == cached_data

    def test_load_step_output_missing_file(self, base_step):
        """Test that loading missing output file raises ValueError."""
        step, _ = base_step

        with pytest.raises(ValueError, match="Cannot find output for step"):
            step.load_step_output('nonexistent')

    def test_save_step_output_clears_cache(self, base_step):
        """Test that saving with clear_cache=True removes from cache."""
        step, _ = base_step

        # Add to cache
        step.step_outputs_cache['test'] = {'old': 'data'}

        # Save with clear_cache=True
        output_data = {'final_output': {'new': 'data'}}
        step.save_step_output(output_data, clear_cache=True)

        # Cache should be cleared
        assert 'test' not in step.step_outputs_cache
