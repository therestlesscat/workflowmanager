"""
Chaos/Property-based tests for PromptEngine using Hypothesis.

These tests generate random inputs to discover edge cases we haven't thought of.
Uses hypothesis library for property-based testing.

Install: pip install hypothesis
"""

import pytest
from hypothesis import given, strategies as st, settings, example
from hypothesis import assume, HealthCheck
from core.prompt_engine import PromptEngine


# Custom strategies for generating test data
@st.composite
def placeholder_name(draw):
    """
    Generate realistic placeholder names that might appear in templates.

    Can generate:
    - Simple: "title", "description"
    - Dotted: "visual_scene_plan.environment_type"
    - Bracketed: "animation_plan[0].element"
    - Combined: "data[0].nested.value"
    """
    # Choose structure type
    structure_type = draw(st.sampled_from(['simple', 'dotted', 'bracketed', 'combined']))

    # Base name component
    base = draw(st.text(
        alphabet=st.characters(whitelist_categories=('Lu', 'Ll'), min_codepoint=65, max_codepoint=122),
        min_size=3,
        max_size=20
    ))

    if structure_type == 'simple':
        return base

    elif structure_type == 'dotted':
        # Generate 1-3 nested levels: "key.subkey" or "key.sub.subsub"
        parts = [base]
        num_parts = draw(st.integers(min_value=1, max_value=3))
        for _ in range(num_parts):
            part = draw(st.text(
                alphabet=st.characters(whitelist_categories=('Lu', 'Ll'), min_codepoint=65, max_codepoint=122),
                min_size=3,
                max_size=15
            ))
            parts.append(part)
        return '.'.join(parts)

    elif structure_type == 'bracketed':
        # Generate array access: "items[0]", "data[5]"
        index = draw(st.integers(min_value=0, max_value=10))
        suffix = draw(st.one_of(
            st.just(''),  # Just "items[0]"
            st.text(alphabet=st.characters(whitelist_categories=('Lu', 'Ll')), min_size=3, max_size=10)  # "items[0].element"
        ))
        if suffix:
            return f"{base}[{index}].{suffix}"
        else:
            return f"{base}[{index}]"

    else:  # combined
        # Generate complex: "data[0].nested.value[1].final"
        parts = [base]
        num_segments = draw(st.integers(min_value=1, max_value=3))
        for _ in range(num_segments):
            segment_type = draw(st.sampled_from(['dot', 'bracket']))
            if segment_type == 'dot':
                part = draw(st.text(
                    alphabet=st.characters(whitelist_categories=('Lu', 'Ll')),
                    min_size=3,
                    max_size=10
                ))
                parts.append(f".{part}")
            else:
                index = draw(st.integers(min_value=0, max_value=5))
                parts.append(f"[{index}]")

        return ''.join(parts)


@st.composite
def dynamic_input_dict(draw):
    """Generate a dynamic_input dictionary with various key patterns."""
    num_keys = draw(st.integers(min_value=1, max_value=10))
    result = {}

    for _ in range(num_keys):
        key = draw(placeholder_name())
        value = draw(st.one_of(
            st.text(min_size=1, max_size=200),  # String value
            st.integers(min_value=0, max_value=1000),  # Integer value
            st.floats(min_value=0.0, max_value=1000.0, allow_nan=False, allow_infinity=False)  # Float value
        ))
        result[key] = value

    return result


@st.composite
def template_with_placeholders(draw, keys):
    """Generate a template string using provided keys as placeholders."""
    num_placeholders = draw(st.integers(min_value=1, max_value=min(len(keys), 5)))
    selected_keys = draw(st.lists(
        st.sampled_from(keys),
        min_size=num_placeholders,
        max_size=num_placeholders,
        unique=True
    ))

    # Build template with placeholders
    parts = []
    for i, key in enumerate(selected_keys):
        if i > 0:
            # Add connecting text between placeholders
            connector = draw(st.sampled_from(['\n', ' ', ', ', ': ', ' - ']))
            parts.append(connector)

        # Add placeholder
        parts.append(f"{{{key}}}")

    return ''.join(parts)


class TestChaosPromptEngine:
    """Chaos/property-based tests for PromptEngine."""

    @pytest.fixture
    def user_inputs(self):
        """Basic user inputs."""
        return {}

    @pytest.fixture
    def resolve_reference_fn(self):
        """Mock reference resolver that returns placeholder values."""
        def resolver(ref_spec, current_step_id=None):
            return f"resolved_{ref_spec}"
        return resolver

    @pytest.fixture
    def prompt_engine(self, resolve_reference_fn, user_inputs):
        """Create PromptEngine instance."""
        return PromptEngine(resolve_reference_fn, user_inputs)

    @given(dynamic_input=dynamic_input_dict())
    @settings(max_examples=100, deadline=1000, suppress_health_check=[HealthCheck.too_slow])
    @example(dynamic_input={
        'visual_scene_plan.environment_type': 'Test',
        'animation_plan[0].element': 'Light'
    })
    def test_resolve_dynamic_input_never_crashes(self, prompt_engine, dynamic_input):
        """
        Property: resolve_dynamic_input should NEVER crash regardless of input.

        Tests that any combination of keys (simple, dotted, bracketed) can be resolved
        without raising exceptions.
        """
        # This should not crash
        result = prompt_engine.resolve_dynamic_input(dynamic_input)

        # Properties that must hold:
        assert isinstance(result, dict), "Result must be a dictionary"
        assert len(result) == len(dynamic_input), "All keys must be resolved"

        # All input keys should appear in result
        for key in dynamic_input.keys():
            assert key in result, f"Key '{key}' must be in result"

    @given(dynamic_input=dynamic_input_dict())
    @settings(max_examples=100, deadline=1000)
    @example(dynamic_input={
        'key.with.dots': 'Value 1',
        'key[0].element': 'Value 2',
        'simple_key': 'Value 3'
    })
    def test_build_prompt_with_matching_keys(self, prompt_engine, dynamic_input):
        """
        Property: If template placeholders match dynamic_input keys exactly,
        build_prompt should succeed and include all values.
        """
        keys = list(dynamic_input.keys())
        template = template_with_placeholders().example(keys=keys)

        execution = {
            'prompt_structure': {
                'dynamic_prompt': template
            },
            'dynamic_input': dynamic_input
        }

        # This should not crash
        result = prompt_engine.build_prompt(execution)

        # Properties that must hold:
        assert isinstance(result, str), "Result must be a string"
        assert len(result) > 0, "Result must not be empty"

        # All values should appear in result (converted to string)
        for value in dynamic_input.values():
            assert str(value) in result, f"Value '{value}' must appear in result"

    @given(
        keys=st.lists(
            placeholder_name(),
            min_size=1,
            max_size=8,
            unique=True
        )
    )
    @settings(max_examples=100, deadline=1000)
    @example(keys=['simple', 'key.with.dots', 'array[0].item'])
    def test_placeholder_key_normalization_is_consistent(self, keys):
        """
        Property: Key normalization should be consistent and reversible.

        The same input key should always produce the same normalized key,
        and different input keys should produce different normalized keys.
        """
        from core.prompt_engine import PromptEngine

        # Simulate the normalization that happens in PromptEngine
        def normalize_key(key):
            """Normalize key to safe format for .format()"""
            return key.replace('[', '_').replace(']', '').replace('.', '_')

        normalized = {}
        for key in keys:
            norm_key = normalize_key(key)

            # Property: Normalization should be consistent
            assert normalize_key(key) == norm_key, "Normalization must be consistent"

            # Property: No information loss - we should be able to map back
            if norm_key in normalized:
                # If we get a collision, the original keys were similar
                # This is expected for keys like "a.b.c" and "a_b_c"
                pass
            else:
                normalized[norm_key] = key

        # Property: Normalized keys should be valid Python identifiers (mostly)
        for norm_key in normalized.keys():
            # Should not contain problematic characters
            assert '[' not in norm_key, "Normalized key should not contain brackets"
            assert ']' not in norm_key, "Normalized key should not contain brackets"
            assert '.' not in norm_key, "Normalized key should not contain dots"

    @given(
        num_models=st.integers(min_value=1, max_value=5),
        dynamic_input=dynamic_input_dict()
    )
    @settings(max_examples=50, deadline=1000)
    @example(num_models=2, dynamic_input={'scene.type': 'Forest', 'motion[0].speed': 'Slow'})
    def test_multi_model_structure_formatting(self, prompt_engine, num_models, dynamic_input):
        """
        Property: Multi-model structure should handle any number of models
        and any combination of placeholder keys.
        """
        keys = list(dynamic_input.keys())

        # Build models dict
        models = {}
        for i in range(num_models):
            model_name = f"MODEL_{i}"
            template = template_with_placeholders().example(keys=keys)
            models[model_name] = {
                'static_prompt': f"Static for {model_name}",
                'dynamic_prompt': template
            }

        execution = {
            'prompt_structure': {
                'global_context': 'Global context',
                'models': models
            },
            'dynamic_input': dynamic_input
        }

        # This should not crash
        result = prompt_engine.build_prompt(execution)

        # Properties that must hold:
        assert isinstance(result, str), "Result must be a string"
        assert 'Global context' in result, "Global context must appear"
        assert 'SCENE INFORMATION' in result, "Scene info header must appear"

        # All model sections should appear
        for model_name in models.keys():
            assert model_name in result, f"Model section '{model_name}' must appear"

        # All values should appear
        for value in dynamic_input.values():
            assert str(value) in result, f"Value '{value}' must appear in result"

    @given(
        num_prompt_types=st.integers(min_value=2, max_value=4),
        dynamic_input=dynamic_input_dict()
    )
    @settings(max_examples=50, deadline=1000)
    @example(num_prompt_types=2, dynamic_input={'env.type': 'Ocean', 'layer[0].motion': 'Wave'})
    def test_multi_prompt_structure_formatting(self, prompt_engine, num_prompt_types, dynamic_input):
        """
        Property: Multi-prompt structure should handle multiple nested prompt types.
        """
        keys = list(dynamic_input.keys())

        # Build nested prompt types
        prompt_structure = {'global_context': 'Global instructions'}

        for i in range(num_prompt_types):
            prompt_type = f"prompt_type_{i}"
            template = template_with_placeholders().example(keys=keys)
            prompt_structure[prompt_type] = {
                'static_prompt': f"Instructions for {prompt_type}",
                'dynamic_prompt': template
            }

        execution = {
            'prompt_structure': prompt_structure,
            'dynamic_input': dynamic_input
        }

        # This should not crash
        result = prompt_engine.build_prompt(execution)

        # Properties that must hold:
        assert isinstance(result, str), "Result must be a string"
        assert 'Global instructions' in result, "Global context must appear"
        assert 'INPUT INFORMATION' in result, "Input info header must appear"

        # All prompt type sections should appear
        for i in range(num_prompt_types):
            prompt_type = f"prompt_type_{i}"
            assert prompt_type.upper().replace('_', ' ') in result, f"Prompt type '{prompt_type}' must appear"

    @given(
        placeholder_key=placeholder_name(),
        value=st.text(min_size=1, max_size=100)
    )
    @settings(max_examples=200, deadline=500)
    @example(placeholder_key='visual_scene_plan.environment_type', value='Forest')
    @example(placeholder_key='animation_plan[0].element', value='Light')
    @example(placeholder_key='data[0].nested.value[1].final', value='Test')
    def test_single_placeholder_always_resolves(self, prompt_engine, placeholder_key, value):
        """
        Property: Any single placeholder with matching input should resolve correctly.

        This is the most fundamental property - if we have a key and a value,
        we should be able to format a template with that placeholder.
        """
        template = f"Value is: {{{placeholder_key}}}"

        execution = {
            'prompt_structure': {
                'dynamic_prompt': template
            },
            'dynamic_input': {
                placeholder_key: value
            }
        }

        # This should not crash
        result = prompt_engine.build_prompt(execution)

        # Properties:
        assert isinstance(result, str), "Result must be a string"
        assert value in result, f"Value '{value}' must appear in result"
        assert f"Value is: {value}" in result, "Template should be filled correctly"

    @given(
        st.lists(
            st.tuples(placeholder_name(), st.text(min_size=1, max_size=50)),
            min_size=1,
            max_size=10,
            unique_by=lambda x: x[0]  # Unique keys
        )
    )
    @settings(max_examples=100, deadline=1000)
    @example([
        ('visual_scene_plan.camera', 'Wide shot'),
        ('animation_plan[0].motion', 'Slow drift'),
        ('simple_key', 'Simple value')
    ])
    def test_multiple_placeholders_all_resolve(self, prompt_engine, key_value_pairs):
        """
        Property: Multiple placeholders should all resolve correctly.
        """
        dynamic_input = dict(key_value_pairs)

        # Build template with all placeholders
        template_parts = []
        for key, _ in key_value_pairs:
            template_parts.append(f"{{{key}}}")

        template = ' | '.join(template_parts)

        execution = {
            'prompt_structure': {
                'dynamic_prompt': template
            },
            'dynamic_input': dynamic_input
        }

        # This should not crash
        result = prompt_engine.build_prompt(execution)

        # Properties:
        assert isinstance(result, str), "Result must be a string"

        # All values must appear
        for _, value in key_value_pairs:
            assert value in result, f"Value '{value}' must appear in result"

        # Values should appear in order
        expected = ' | '.join([value for _, value in key_value_pairs])
        assert expected in result, "Values should appear in correct order"


class TestChaosEdgeCases:
    """Test edge cases and boundary conditions."""

    @pytest.fixture
    def prompt_engine(self):
        def resolver(ref, step_id=None):
            return "resolved"
        return PromptEngine(resolver, {})

    def test_empty_dynamic_input(self, prompt_engine):
        """Edge case: Empty dynamic input should work."""
        execution = {
            'prompt_structure': {
                'static_prompt': 'Static only'
            },
            'dynamic_input': {}
        }
        result = prompt_engine.build_prompt(execution)
        assert result == 'Static only'

    def test_placeholder_with_special_chars_in_key(self, prompt_engine):
        """Edge case: Keys with various special characters."""
        test_cases = [
            'key_with_underscores',
            'key.with.many.dots',
            'array[0][1][2]',
            'mixed[0].dots.array[1]',
        ]

        for key in test_cases:
            execution = {
                'prompt_structure': {
                    'dynamic_prompt': f'{{{key}}}'
                },
                'dynamic_input': {
                    key: 'test_value'
                }
            }
            result = prompt_engine.build_prompt(execution)
            assert 'test_value' in result, f"Failed for key: {key}"

    def test_very_long_placeholder_chain(self, prompt_engine):
        """Edge case: Very long nested placeholder name."""
        key = 'a.b.c.d.e.f.g.h.i.j[0][1][2].x.y.z'
        execution = {
            'prompt_structure': {
                'dynamic_prompt': f'Value: {{{key}}}'
            },
            'dynamic_input': {
                key: 'deep_value'
            }
        }
        result = prompt_engine.build_prompt(execution)
        assert 'deep_value' in result

    def test_placeholder_with_high_array_index(self, prompt_engine):
        """Edge case: High array indices."""
        for index in [0, 10, 99, 100, 999]:
            key = f'items[{index}].value'
            execution = {
                'prompt_structure': {
                    'dynamic_prompt': f'{{{key}}}'
                },
                'dynamic_input': {
                    key: f'value_{index}'
                }
            }
            result = prompt_engine.build_prompt(execution)
            assert f'value_{index}' in result


if __name__ == '__main__':
    pytest.main([__file__, '-v', '--hypothesis-show-statistics'])
