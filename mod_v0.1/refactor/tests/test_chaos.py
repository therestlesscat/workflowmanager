"""
Chaos tests for edge cases and robustness.

Tests with random inputs, boundary conditions, and unusual scenarios.
Uses hypothesis for property-based testing.
"""

import pytest
import json
import os
import tempfile
import shutil
from unittest.mock import Mock
from hypothesis import given, strategies as st, settings, HealthCheck
from steps.base_step import BaseStep
from core.prompt_engine import PromptEngine
from core.api_executor import APIExecutor


class ConcreteStep(BaseStep):
    """Concrete implementation of BaseStep for testing."""

    def execute(self) -> bool:
        return True


class TestChaosBaseStepNestedValue:
    """Chaos tests for BaseStep nested value operations."""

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

    @given(st.dictionaries(st.text(min_size=1, max_size=20), st.integers()))
    @settings(max_examples=50, deadline=None, suppress_health_check=[HealthCheck.function_scoped_fixture])
    def test_get_nested_value_random_flat_dicts(self, base_step, dictionary):
        """Test getting values from random flat dictionaries."""
        step, _ = base_step

        if dictionary:  # Only test non-empty dicts
            # Pick a random key that exists
            key = list(dictionary.keys())[0]
            result = step._get_nested_value(dictionary, key)
            assert result == dictionary[key]

    @given(
        st.text(min_size=1, max_size=50).filter(lambda x: '.' not in x and '[' not in x),
        st.integers(min_value=-1000, max_value=1000)
    )
    @settings(max_examples=30, deadline=None, suppress_health_check=[HealthCheck.function_scoped_fixture])
    def test_set_nested_value_simple_paths(self, base_step, key, value):
        """Test setting values with random simple paths."""
        step, _ = base_step

        data = {}
        step._set_nested_value(data, key, value)

        assert key in data
        assert data[key] == value

    @given(st.lists(st.integers(), min_size=0, max_size=10))
    @settings(max_examples=30, deadline=None, suppress_health_check=[HealthCheck.function_scoped_fixture])
    def test_get_nested_value_array_access(self, base_step, int_list):
        """Test array access with random list sizes."""
        step, _ = base_step

        if int_list:  # Only test non-empty lists
            data = {'items': int_list}
            # Access first element
            result = step._get_nested_value(data, 'items[0]')
            assert result == int_list[0]

            # Test invalid index raises error
            with pytest.raises(ValueError):
                step._get_nested_value(data, f'items[{len(int_list)}]')


class TestChaosPromptEngine:
    """Chaos tests for PromptEngine with unusual inputs."""

    @pytest.fixture
    def prompt_engine(self):
        """Create PromptEngine with empty user_inputs."""
        return PromptEngine(
            resolve_reference_fn=Mock(return_value="mocked"),
            user_inputs={}
        )

    @given(st.text(min_size=0, max_size=1000))
    @settings(max_examples=30, deadline=None, suppress_health_check=[HealthCheck.function_scoped_fixture])
    def test_build_prompt_random_static_prompts(self, prompt_engine, static_text):
        """Test building prompts with random static text."""
        execution = {
            'prompt_structure': {
                'static_prompt': static_text
            }
        }

        prompt = prompt_engine.build_prompt(execution)

        # Should contain the static text (or be the static text)
        assert static_text in prompt or prompt == static_text

    @given(st.dictionaries(
        st.text(min_size=1, max_size=20, alphabet=st.characters(whitelist_categories=('Lu', 'Ll'))),
        st.text(min_size=0, max_size=100),
        min_size=0,
        max_size=10
    ))
    @settings(max_examples=30, deadline=None, suppress_health_check=[HealthCheck.function_scoped_fixture])
    def test_build_prompt_random_output_formats(self, prompt_engine, output_format):
        """Test building prompts with random output_format structures."""
        execution = {
            'prompt_structure': {
                'static_prompt': 'Test',
                'output_format': output_format
            }
        }

        # Should not crash with any dict structure
        prompt = prompt_engine.build_prompt(execution)
        assert isinstance(prompt, str)
        assert 'Test' in prompt


class TestChaosAPIExecutor:
    """Chaos tests for APIExecutor with unusual inputs."""

    @pytest.fixture
    def api_executor(self):
        """Create APIExecutor with mock AI provider."""
        return APIExecutor(ai_provider=Mock(), cancel_event=None)

    @given(st.dictionaries(
        st.text(min_size=1, max_size=20, alphabet=st.characters(whitelist_categories=('Lu', 'Ll'))),
        st.fixed_dictionaries({
            'type': st.sampled_from(['string', 'number', 'integer', 'boolean', 'array', 'object'])
        }),
        min_size=0,
        max_size=10
    ))
    @settings(max_examples=30, deadline=None, suppress_health_check=[HealthCheck.function_scoped_fixture])
    def test_build_simple_schema_random_properties(self, api_executor, properties):
        """Test building schemas with random property sets."""
        schema = api_executor.build_simple_schema(
            schema_name="random_schema",
            properties=properties,
            required=list(properties.keys())[:3]  # Require first 3 keys
        )

        # Should build valid schema structure
        assert schema['json_schema']['name'] == 'random_schema'
        assert 'schema' in schema['json_schema']
        assert isinstance(schema['json_schema']['schema']['properties'], dict)

    @given(st.dictionaries(st.text(min_size=1, max_size=50), st.integers()))
    @settings(max_examples=30, deadline=None, suppress_health_check=[HealthCheck.function_scoped_fixture])
    def test_execute_parses_random_json_dicts(self, api_executor, data_dict):
        """Test parsing random JSON dictionaries."""
        api_executor.ai_provider.call_api.return_value = json.dumps(data_dict)

        result = api_executor.execute(
            prompt='Test',
            system_message='System',
            response_format={}
        )

        assert result == data_dict


class TestChaosReferenceResolution:
    """Chaos tests for reference resolution with edge cases."""

    @pytest.fixture
    def base_step_with_outputs(self):
        """Create BaseStep with various step outputs."""
        temp_dir = tempfile.mkdtemp()
        ws_folder = os.path.join(temp_dir, 'ws')
        os.makedirs(ws_folder)

        # Create step outputs with nested structures
        step1_output = {
            'final_output': {
                'simple_value': 42,
                'nested': {
                    'deep': {
                        'value': 'found it'
                    }
                },
                'array': [1, 2, 3, {'key': 'val'}]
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

    def test_resolve_deeply_nested_reference(self, base_step_with_outputs):
        """Test resolving deeply nested references."""
        step, _ = base_step_with_outputs

        ref_spec = {'$ref': 'step1.final_output.nested.deep.value'}
        result = step.resolve_reference(ref_spec)

        assert result == 'found it'

    def test_resolve_reference_to_array_element(self, base_step_with_outputs):
        """Test resolving reference to array element."""
        step, _ = base_step_with_outputs

        ref_spec = {'$ref': 'step1.final_output.array[0]'}
        result = step.resolve_reference(ref_spec)

        assert result == 1

    def test_resolve_reference_to_nested_array_object(self, base_step_with_outputs):
        """Test resolving reference to object within array."""
        step, _ = base_step_with_outputs

        ref_spec = {'$ref': 'step1.final_output.array[3].key'}
        result = step.resolve_reference(ref_spec)

        assert result == 'val'

    def test_resolve_reference_with_invalid_array_index(self, base_step_with_outputs):
        """Test that invalid array index raises appropriate error."""
        step, _ = base_step_with_outputs

        ref_spec = {'$ref': 'step1.final_output.array[999]'}

        with pytest.raises(ValueError, match="Array index .* out of range"):
            step.resolve_reference(ref_spec)


class TestChaosOutputConstruction:
    """Chaos tests for output construction with unusual data."""

    @pytest.fixture
    def base_step(self):
        """Create BaseStep with complex output contract."""
        temp_dir = tempfile.mkdtemp()
        ws_folder = os.path.join(temp_dir, 'ws')
        os.makedirs(ws_folder)

        step_config = {
            'output_contract': {
                'final_output': {
                    'type': 'object',
                    'properties': {},
                    'required': []
                }
            },
            'output_mapping': {}
        }

        step = ConcreteStep(
            step_id='test',
            step_config=step_config,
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

    @given(st.dictionaries(
        st.text(min_size=1, max_size=20, alphabet=st.characters(whitelist_categories=('Lu', 'Ll'))),
        st.one_of(st.text(), st.integers(), st.floats(allow_nan=False), st.booleans()),
        min_size=1,
        max_size=20
    ))
    @settings(max_examples=30, deadline=None, suppress_health_check=[HealthCheck.function_scoped_fixture])
    def test_construct_output_with_random_user_inputs(self, base_step, user_inputs):
        """Test output construction with random user_inputs."""
        step, _ = base_step

        # Set random user inputs
        step.user_inputs = user_inputs

        # Update output_mapping to map first key
        if user_inputs:
            first_key = list(user_inputs.keys())[0]
            step.step_config['output_mapping'] = {'output_field': first_key}

        # Should construct without errors
        output = step.construct_step_output(skip_validation=True)

        assert 'final_output' in output

    def test_construct_output_with_unicode_characters(self, base_step):
        """Test output construction with various Unicode characters."""
        step, _ = base_step

        step.user_inputs = {
            'emoji': '😀🎉',
            'chinese': '你好世界',
            'arabic': 'مرحبا',
            'special': '™®©'
        }

        step.step_config['output_mapping'] = {
            'emoji_field': 'emoji',
            'chinese_field': 'chinese',
            'arabic_field': 'arabic',
            'special_field': 'special'
        }

        output = step.construct_step_output(skip_validation=True)

        assert output['final_output']['emoji_field'] == '😀🎉'
        assert output['final_output']['chinese_field'] == '你好世界'
        assert output['final_output']['arabic_field'] == 'مرحبا'

    def test_construct_output_with_large_nested_structure(self, base_step):
        """Test output construction with deeply nested data."""
        step, _ = base_step

        # Create deeply nested structure
        nested = {'level': 0}
        current = nested
        for i in range(1, 10):
            current['next'] = {'level': i}
            current = current['next']

        step.user_inputs = {'deep_data': nested}
        step.step_config['output_mapping'] = {'result': 'deep_data'}

        output = step.construct_step_output(skip_validation=True)

        # Verify deeply nested data is preserved
        assert output['final_output']['result']['level'] == 0
        assert output['final_output']['result']['next']['level'] == 1


class TestChaosEdgeCases:
    """Chaos tests for unusual edge cases."""

    def test_empty_workflow_configuration(self):
        """Test handling of minimal/empty workflow configuration."""
        temp_dir = tempfile.mkdtemp()
        ws_folder = os.path.join(temp_dir, 'ws')
        os.makedirs(ws_folder)

        try:
            step = ConcreteStep(
                step_id='test',
                step_config={'output_contract': {'final_output': {'type': 'object', 'properties': {}, 'required': []}}},
                workflow={},  # Empty workflow
                user_inputs={},
                step_outputs_cache={},
                ws_folder=ws_folder,
                project_folder=temp_dir,
                ai_provider=Mock(),
                logger=Mock()
            )

            # Should not crash with empty workflow
            assert step.workflow == {}
            assert step.execute() == True

        finally:
            shutil.rmtree(temp_dir, ignore_errors=True)

    def test_massive_user_inputs_dictionary(self):
        """Test handling of very large user_inputs dictionary."""
        temp_dir = tempfile.mkdtemp()
        ws_folder = os.path.join(temp_dir, 'ws')
        os.makedirs(ws_folder)

        try:
            # Create large user_inputs dict
            large_inputs = {f'key_{i}': f'value_{i}' for i in range(1000)}

            step = ConcreteStep(
                step_id='test',
                step_config={'output_contract': {'final_output': {'type': 'object', 'properties': {}, 'required': []}}},
                workflow={'steps': []},
                user_inputs=large_inputs,
                step_outputs_cache={},
                ws_folder=ws_folder,
                project_folder=temp_dir,
                ai_provider=Mock(),
                logger=Mock()
            )

            # Should handle large dict without issues
            assert len(step.user_inputs) == 1000
            assert step.user_inputs['key_0'] == 'value_0'
            assert step.user_inputs['key_999'] == 'value_999'

        finally:
            shutil.rmtree(temp_dir, ignore_errors=True)
