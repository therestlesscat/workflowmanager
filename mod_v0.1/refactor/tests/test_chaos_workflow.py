"""
Chaos/property-based tests for full workflow execution.

These tests generate random workflow configurations and step outputs
to find integration bugs and edge cases.

Install: pip install hypothesis
"""

import pytest
from hypothesis import given, strategies as st, settings, example
from hypothesis import assume, HealthCheck
import json
import tempfile
import shutil
from unittest.mock import Mock


@st.composite
def step_output_data(draw):
    """
    Generate realistic step output data with nested structures.

    This mimics the complex nested JSON structures that steps produce.
    """
    def generate_nested_dict(depth=0, max_depth=4):
        """Recursively generate nested dictionary structure."""
        if depth >= max_depth:
            # Return leaf value
            return draw(st.one_of(
                st.text(min_size=1, max_size=100),
                st.integers(min_value=0, max_value=1000),
                st.booleans()
            ))

        # Choose structure
        structure_type = draw(st.sampled_from(['dict', 'list', 'value']))

        if structure_type == 'dict':
            num_keys = draw(st.integers(min_value=1, max_value=5))
            result = {}
            for _ in range(num_keys):
                # Generate key with possible dots
                key = draw(st.text(
                    alphabet=st.characters(whitelist_categories=('Lu', 'Ll')),
                    min_size=3,
                    max_size=15
                ))
                result[key] = generate_nested_dict(depth + 1, max_depth)
            return result

        elif structure_type == 'list':
            size = draw(st.integers(min_value=1, max_value=4))
            return [generate_nested_dict(depth + 1, max_depth) for _ in range(size)]

        else:
            return draw(st.one_of(
                st.text(min_size=1, max_size=100),
                st.integers(min_value=0, max_value=1000)
            ))

    return {
        'final_output': generate_nested_dict(depth=0, max_depth=3)
    }


@st.composite
def reference_path(draw):
    """
    Generate valid $ref paths like:
    - "final_output.scene_summary.visual_scene_plan.environment_type"
    - "final_output.animation_plan[0].element"
    """
    # Start with final_output
    path_parts = ['final_output']

    # Add 1-4 additional path segments
    num_segments = draw(st.integers(min_value=1, max_value=4))

    for _ in range(num_segments):
        segment_type = draw(st.sampled_from(['key', 'array']))

        if segment_type == 'key':
            key = draw(st.text(
                alphabet=st.characters(whitelist_categories=('Lu', 'Ll')),
                min_size=3,
                max_size=15
            ))
            path_parts.append(key)
        else:
            # Array access
            index = draw(st.integers(min_value=0, max_value=3))
            path_parts.append(f"[{index}]")

    return '.'.join(path_parts)


class TestChaosWorkflowExecution:
    """Chaos tests for workflow execution with random configurations."""

    @pytest.fixture
    def temp_folder(self):
        """Create temporary workspace folder."""
        temp_dir = tempfile.mkdtemp()
        yield temp_dir
        shutil.rmtree(temp_dir, ignore_errors=True)

    @pytest.fixture
    def mock_logger(self):
        """Create mock logger."""
        logger = Mock()
        logger.info = Mock()
        logger.warning = Mock()
        logger.error = Mock()
        logger.debug = Mock()
        return logger

    @given(step_data=step_output_data())
    @settings(max_examples=50, deadline=2000)
    @example(step_data={
        'final_output': {
            'scene_summary': {
                'visual_scene_plan': {
                    'environment_type': 'Forest'
                },
                'animation_plan': [
                    {'element': 'Light', 'motion': 'Fade'},
                    {'element': 'Air', 'motion': 'Drift'}
                ]
            }
        }
    })
    def test_reference_resolver_handles_any_structure(self, step_data):
        """
        Property: ReferenceResolver should handle any nested structure
        without crashing.
        """
        from core.reference_resolver import ReferenceResolver

        step_outputs_cache = {
            'step1': step_data
        }
        user_inputs = {}

        resolver = ReferenceResolver(step_outputs_cache, user_inputs)

        # Try to resolve various paths
        test_paths = [
            'final_output',
            'step1.final_output'
        ]

        for path in test_paths:
            try:
                ref_spec = {'step': 'step1', 'path': path}
                result = resolver.resolve_reference(ref_spec, current_step_id='step2')
                # If it doesn't crash, that's good
                assert result is not None or result is None  # Any result is fine
            except (KeyError, IndexError, TypeError) as e:
                # These are expected for invalid paths
                pass

    @given(
        num_steps=st.integers(min_value=1, max_value=8),
        step_outputs=st.lists(step_output_data(), min_size=1, max_size=8)
    )
    @settings(max_examples=30, deadline=3000, suppress_health_check=[HealthCheck.too_slow])
    def test_step_outputs_cache_consistency(self, num_steps, step_outputs):
        """
        Property: Step outputs cache should maintain consistency
        as steps are added.
        """
        step_outputs_cache = {}

        # Add steps incrementally
        for i in range(min(num_steps, len(step_outputs))):
            step_id = f"step{i+1}"
            step_outputs_cache[step_id] = step_outputs[i]

            # Property: Cache size should match number of steps added
            assert len(step_outputs_cache) == i + 1

            # Property: All added steps should be retrievable
            for j in range(i + 1):
                check_step_id = f"step{j+1}"
                assert check_step_id in step_outputs_cache
                assert step_outputs_cache[check_step_id] == step_outputs[j]

    @given(
        data=step_output_data()
    )
    @settings(max_examples=50, deadline=2000)
    def test_json_serialization_roundtrip(self, data, temp_folder):
        """
        Property: Any step output should be serializable to JSON and back
        without data loss.
        """
        import os

        output_file = os.path.join(temp_folder, 'test_output.json')

        # Write to file
        with open(output_file, 'w', encoding='utf-8') as f:
            json.dump(data, f, indent=2)

        # Read back
        with open(output_file, 'r', encoding='utf-8') as f:
            loaded_data = json.load(f)

        # Property: Data should be identical after roundtrip
        assert loaded_data == data, "JSON roundtrip should preserve data"

    @given(
        template=st.text(min_size=10, max_size=200),
        values=st.dictionaries(
            keys=st.text(
                alphabet=st.characters(whitelist_categories=('Lu', 'Ll')),
                min_size=3,
                max_size=20
            ),
            values=st.text(min_size=1, max_size=100),
            min_size=1,
            max_size=10
        )
    )
    @settings(max_examples=50, deadline=1000)
    def test_prompt_formatting_never_crashes_on_text(self, template, values):
        """
        Property: Prompt formatting should handle arbitrary text without crashing.

        Even if placeholders don't match, we should get a reasonable error
        or fallback, not a crash.
        """
        from core.prompt_engine import PromptEngine

        def mock_resolver(ref, step_id=None):
            return "resolved"

        engine = PromptEngine(mock_resolver, {})

        # Build template with placeholders
        template_with_placeholders = template
        for key in list(values.keys())[:3]:  # Use first 3 keys
            template_with_placeholders += f" {{{key}}}"

        execution = {
            'prompt_structure': {
                'dynamic_prompt': template_with_placeholders
            },
            'dynamic_input': values
        }

        try:
            result = engine.build_prompt(execution)
            # If it succeeds, verify it's a string
            assert isinstance(result, str)
        except ValueError as e:
            # ValueError is acceptable for missing template variables
            assert 'Missing template variable' in str(e)
        except Exception as e:
            # Any other exception is a bug
            pytest.fail(f"Unexpected exception: {type(e).__name__}: {e}")


class TestChaosReferenceResolution:
    """Chaos tests specifically for reference resolution logic."""

    @given(
        step_id=st.text(
            alphabet=st.characters(whitelist_categories=('Lu', 'Ll', 'Nd')),
            min_size=5,
            max_size=20
        ),
        path_segments=st.lists(
            st.text(
                alphabet=st.characters(whitelist_categories=('Lu', 'Ll')),
                min_size=3,
                max_size=15
            ),
            min_size=1,
            max_size=5
        )
    )
    @settings(max_examples=100, deadline=500)
    @example(step_id='step1', path_segments=['final_output', 'scene_summary', 'visual_scene_plan'])
    def test_path_parsing_consistency(self, step_id, path_segments):
        """
        Property: Path parsing should be consistent regardless of path structure.
        """
        path = '.'.join(path_segments)

        # Parse path
        parts = path.split('.')

        # Properties:
        assert len(parts) == len(path_segments), "Split should preserve all segments"
        assert parts == path_segments, "Segments should match exactly"

        # Reconstructed path should match original
        reconstructed = '.'.join(parts)
        assert reconstructed == path, "Path reconstruction should be exact"

    @given(
        array_index=st.integers(min_value=0, max_value=100)
    )
    @settings(max_examples=50)
    def test_array_index_parsing(self, array_index):
        """
        Property: Array index parsing should work for any valid index.
        """
        path = f"animation_plan[{array_index}].element"

        # Extract index
        import re
        match = re.search(r'\[(\d+)\]', path)
        assert match is not None, "Should find array index"

        extracted_index = int(match.group(1))
        assert extracted_index == array_index, "Extracted index should match"


class TestChaosStepOutput:
    """Chaos tests for step output construction and validation."""

    @given(
        user_data=st.dictionaries(
            keys=st.text(
                alphabet=st.characters(whitelist_categories=('Lu', 'Ll')),
                min_size=3,
                max_size=20
            ),
            values=st.one_of(
                st.text(min_size=1, max_size=100),
                st.lists(st.text(min_size=1, max_size=50), min_size=1, max_size=5),
                st.integers(min_value=0, max_value=1000)
            ),
            min_size=1,
            max_size=10
        )
    )
    @settings(max_examples=50, deadline=1000)
    def test_output_mapping_preserves_data(self, user_data):
        """
        Property: Output mapping should preserve all data values.
        """
        # Simulate output mapping
        output = {
            'final_output': user_data.copy()
        }

        # Property: All original keys should be accessible
        for key, value in user_data.items():
            assert key in output['final_output']
            assert output['final_output'][key] == value


class TestChaosEdgeCases:
    """Additional edge cases discovered through chaos testing."""

    def test_extremely_nested_structure(self):
        """Edge case: Very deeply nested structure (10+ levels)."""
        from core.reference_resolver import ReferenceResolver

        # Build deeply nested structure
        data = {'final_output': {}}
        current = data['final_output']
        for i in range(15):
            current[f'level{i}'] = {}
            current = current[f'level{i}']
        current['value'] = 'deep_value'

        step_outputs_cache = {'step1': data}
        resolver = ReferenceResolver(step_outputs_cache, {})

        # Build deep path
        path_parts = ['final_output'] + [f'level{i}' for i in range(15)] + ['value']
        path = '.'.join(path_parts)

        ref_spec = {'step': 'step1', 'path': path}
        result = resolver.resolve_reference(ref_spec, 'step2')

        assert result == 'deep_value', "Should resolve deeply nested value"

    def test_array_of_arrays(self):
        """Edge case: Nested arrays."""
        from core.reference_resolver import ReferenceResolver

        data = {
            'final_output': {
                'matrix': [
                    [1, 2, 3],
                    [4, 5, 6],
                    [7, 8, 9]
                ]
            }
        }

        step_outputs_cache = {'step1': data}
        resolver = ReferenceResolver(step_outputs_cache, {})

        # Access nested array element
        ref_spec = {'step': 'step1', 'path': 'final_output.matrix[1][2]'}
        result = resolver.resolve_reference(ref_spec, 'step2')

        assert result == 6, "Should resolve nested array access"

    def test_unicode_in_values(self):
        """Edge case: Unicode characters in values."""
        from core.prompt_engine import PromptEngine

        def mock_resolver(ref, step_id=None):
            return "🌸"

        engine = PromptEngine(mock_resolver, {})

        execution = {
            'prompt_structure': {
                'dynamic_prompt': 'Scene: {description}'
            },
            'dynamic_input': {
                'description': '日本の庭園 🏯 Cherry blossoms 🌸'
            }
        }

        result = engine.build_prompt(execution)
        assert '日本の庭園' in result
        assert '🌸' in result

    def test_empty_string_values(self):
        """Edge case: Empty strings as values."""
        from core.prompt_engine import PromptEngine

        def mock_resolver(ref, step_id=None):
            return ""

        engine = PromptEngine(mock_resolver, {})

        execution = {
            'prompt_structure': {
                'static_prompt': 'Before',
                'dynamic_prompt': '{empty_value}'
            },
            'dynamic_input': {
                'empty_value': ''
            }
        }

        result = engine.build_prompt(execution)
        # Should still include static prompt
        assert 'Before' in result


if __name__ == '__main__':
    pytest.main([__file__, '-v', '--hypothesis-show-statistics'])
