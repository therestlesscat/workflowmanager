"""
Unit tests for PromptEngine module.

Tests prompt construction, dynamic input resolution, and refinement prompt building.
"""

import pytest
from core.prompt_engine import PromptEngine


class TestPromptEngine:
    """Test PromptEngine functionality."""

    @pytest.fixture
    def user_inputs(self):
        """Sample user inputs."""
        return {
            'aesthetic_title': 'Cyberpunk Future',
            'selected_idea': {
                'title': 'Neon City',
                'description': 'A futuristic cityscape'
            },
            'selected_concept': {
                'aesthetic_title': 'Dark Tech',
                'aesthetic_description': 'Dystopian technology',
                'aesthetic_emotional_summary': 'Tense and mysterious'
            }
        }

    @pytest.fixture
    def resolve_reference_fn(self):
        """Mock reference resolver."""
        def resolver(ref_spec, current_step_id=None):
            # Simple mock that returns a fixed value
            return "resolved_value"
        return resolver

    @pytest.fixture
    def prompt_engine(self, resolve_reference_fn, user_inputs):
        """Create PromptEngine instance."""
        return PromptEngine(resolve_reference_fn, user_inputs)

    def test_build_prompt_static_only(self, prompt_engine):
        """Test building prompt with only static content."""
        execution = {
            'prompt_structure': {
                'static_prompt': 'This is a static prompt'
            }
        }

        result = prompt_engine.build_prompt(execution)
        assert result == 'This is a static prompt'

    def test_build_prompt_dynamic_only(self, prompt_engine):
        """Test building prompt with only dynamic content."""
        execution = {
            'prompt_structure': {
                'dynamic_prompt': 'Generate content for {aesthetic_title}'
            },
            'dynamic_input': {
                'aesthetic_title': '{aesthetic_title}'
            }
        }

        result = prompt_engine.build_prompt(execution)
        assert result == 'Generate content for Cyberpunk Future'

    def test_build_prompt_combined(self, prompt_engine):
        """Test building prompt with both static and dynamic content."""
        execution = {
            'prompt_structure': {
                'static_prompt': 'Static intro',
                'dynamic_prompt': 'Dynamic part: {aesthetic_title}'
            },
            'dynamic_input': {
                'aesthetic_title': '{aesthetic_title}'
            }
        }

        result = prompt_engine.build_prompt(execution)
        assert result == 'Static intro\n\nDynamic part: Cyberpunk Future'

    def test_resolve_dynamic_input_template_variable(self, prompt_engine):
        """Test resolving template variables."""
        dynamic_input = {
            'title': '{aesthetic_title}'
        }

        result = prompt_engine.resolve_dynamic_input(dynamic_input)
        assert result['title'] == 'Cyberpunk Future'

    def test_resolve_dynamic_input_reference(self, prompt_engine):
        """Test resolving $ref references."""
        dynamic_input = {
            'previous_output': {
                '$ref': 'step1.output.field'
            }
        }

        result = prompt_engine.resolve_dynamic_input(dynamic_input)
        assert result['previous_output'] == 'resolved_value'

    def test_resolve_dynamic_input_direct_value(self, prompt_engine):
        """Test direct values pass through unchanged."""
        dynamic_input = {
            'fixed_value': 'Some fixed text'
        }

        result = prompt_engine.resolve_dynamic_input(dynamic_input)
        assert result['fixed_value'] == 'Some fixed text'

    def test_build_selected_idea_structure(self, prompt_engine):
        """Test building selected_idea structure with aesthetic context."""
        result = prompt_engine._build_selected_idea_structure()

        assert result['aesthetic_title'] == 'Dark Tech'
        assert result['aesthetic_description'] == 'Dystopian technology'
        assert result['aesthetic_emotional_summary'] == 'Tense and mysterious'
        assert result['idea']['title'] == 'Neon City'

    def test_build_refinement_prompt_no_history(self, prompt_engine):
        """Test refinement prompt without history."""
        current_data = {
            'prompt1': 'Original prompt text',
            'prompt2': 'Another prompt'
        }
        refinement_requests = {
            'prompt1': 'Make it more dramatic'
        }

        result = prompt_engine.build_refinement_prompt(
            current_data=current_data,
            refinement_requests=refinement_requests,
            refinement_history=[],
            task_description="Test Prompts"
        )

        assert '# TASK: Refine Test Prompts' in result
        assert 'prompt1' in result
        assert 'Make it more dramatic' in result
        assert 'REFINEMENT HISTORY' not in result

    def test_build_refinement_prompt_with_history(self, prompt_engine):
        """Test refinement prompt with history."""
        current_data = {'prompt1': 'Current version'}
        refinement_requests = {'prompt1': 'New feedback'}
        refinement_history = [
            {
                'iteration': 1,
                'timestamp': '2024-01-01T12:00:00',
                'refinement_requests': {
                    'prompt1': 'Previous feedback'
                }
            }
        ]

        result = prompt_engine.build_refinement_prompt(
            current_data=current_data,
            refinement_requests=refinement_requests,
            refinement_history=refinement_history,
            task_description="Test Prompts"
        )

        assert 'REFINEMENT HISTORY' in result
        assert 'Iteration 1' in result
        assert 'Previous feedback' in result
        assert 'New feedback' in result

    def test_build_refinement_prompt_with_character_limits(self, prompt_engine):
        """Test refinement prompt includes character limit warnings."""
        current_data = {'prompt1': 'test'}
        refinement_requests = {'prompt1': 'feedback'}
        character_limits = {'prompt1': 1500, 'prompt2': 2000}

        result = prompt_engine.build_refinement_prompt(
            current_data=current_data,
            refinement_requests=refinement_requests,
            refinement_history=[],
            task_description="Test",
            character_limits=character_limits
        )

        assert 'prompt1 (1500 characters)' in result
        assert 'CRITICAL' in result

    def test_build_prompt_with_dotted_placeholders(self, prompt_engine):
        """Test that placeholders with dots are handled correctly."""
        execution = {
            'prompt_structure': {
                'dynamic_prompt': 'Environment: {visual_scene_plan.environment_type}, Camera: {visual_scene_plan.camera_framing}'
            },
            'dynamic_input': {
                'visual_scene_plan.environment_type': 'Forest clearing',
                'visual_scene_plan.camera_framing': 'Wide shot'
            }
        }

        result = prompt_engine.build_prompt(execution)
        assert 'Environment: Forest clearing' in result
        assert 'Camera: Wide shot' in result

    def test_build_prompt_with_bracket_placeholders(self, prompt_engine):
        """Test that placeholders with brackets are handled correctly."""
        execution = {
            'prompt_structure': {
                'dynamic_prompt': 'Layer 0: {animation_plan[0].element} - {animation_plan[0].motion}, Layer 1: {animation_plan[1].element} - {animation_plan[1].motion}'
            },
            'dynamic_input': {
                'animation_plan[0].element': 'Primary Light',
                'animation_plan[0].motion': 'Gentle fade',
                'animation_plan[1].element': 'Secondary Air',
                'animation_plan[1].motion': 'Slow drift'
            }
        }

        result = prompt_engine.build_prompt(execution)
        assert 'Layer 0: Primary Light - Gentle fade' in result
        assert 'Layer 1: Secondary Air - Slow drift' in result

    def test_build_prompt_multi_model_structure(self, prompt_engine):
        """Test multi-model structure (Step 2 pattern) with complex placeholders."""
        execution = {
            'prompt_structure': {
                'global_context': 'GLOBAL RULES',
                'models': {
                    'SORA_2_A': {
                        'static_prompt': 'Generate cinematic anime prompt',
                        'dynamic_prompt': 'Environment: {visual_scene_plan.environment_type}\nMotion: {animation_plan[0].element} - {animation_plan[0].motion}'
                    },
                    'MIDJOURNEY_A': {
                        'static_prompt': 'Generate Midjourney prompt',
                        'dynamic_prompt': 'Camera: {visual_scene_plan.camera_framing}'
                    }
                }
            },
            'dynamic_input': {
                'visual_scene_plan.environment_type': 'Mountain peak',
                'visual_scene_plan.camera_framing': 'Low angle',
                'animation_plan[0].element': 'Cloud movement',
                'animation_plan[0].motion': 'Slow drift'
            }
        }

        result = prompt_engine.build_prompt(execution)

        # Verify global context
        assert 'GLOBAL RULES' in result

        # Verify scene information section
        assert 'SCENE INFORMATION' in result
        assert 'Mountain peak' in result
        assert 'Low angle' in result
        assert 'Cloud movement' in result

        # Verify model sections
        assert 'SORA_2_A' in result
        assert 'MIDJOURNEY_A' in result
        assert 'Generate cinematic anime prompt' in result
        assert 'Generate Midjourney prompt' in result

    def test_build_prompt_multi_prompt_structure(self, prompt_engine):
        """Test multi-prompt structure (Step 3 pattern) with nested types."""
        execution = {
            'prompt_structure': {
                'global_context': 'Global instructions',
                'motion_2_0': {
                    'static_prompt': 'Motion 2.0 instructions',
                    'dynamic_prompt': 'Scene: {visual_scene_plan.environment_type}'
                },
                'midjourney_animate': {
                    'static_prompt': 'Midjourney Animate instructions',
                    'dynamic_prompt': 'Motion: {animation_plan[0].motion}'
                }
            },
            'dynamic_input': {
                'visual_scene_plan.environment_type': 'Ocean waves',
                'animation_plan[0].motion': 'Rolling motion'
            }
        }

        result = prompt_engine.build_prompt(execution)

        # Verify global context
        assert 'Global instructions' in result

        # Verify input information section
        assert 'INPUT INFORMATION' in result
        assert 'Ocean waves' in result

        # Verify prompt type sections
        assert 'MOTION 2 0' in result  # uppercase with space
        assert 'MIDJOURNEY ANIMATE' in result
        assert 'Motion 2.0 instructions' in result
        assert 'Scene: Ocean waves' in result
        assert 'Rolling motion' in result

    def test_resolve_dynamic_input_with_dotted_refs(self, resolve_reference_fn, user_inputs):
        """Test that dynamic input resolution handles dotted keys from $ref."""
        prompt_engine = PromptEngine(resolve_reference_fn, user_inputs)

        dynamic_input = {
            'visual_scene_plan.environment_type': {
                '$ref': {
                    'step': 'step1',
                    'path': 'final_output.scene_summary.visual_scene_plan.environment_type'
                }
            },
            'animation_plan[0].element': {
                '$ref': {
                    'step': 'step1',
                    'path': 'final_output.scene_summary.animation_plan[0].element'
                }
            }
        }

        result = prompt_engine.resolve_dynamic_input(dynamic_input)

        # Should resolve to mock value
        assert result['visual_scene_plan.environment_type'] == 'resolved_value'
        assert result['animation_plan[0].element'] == 'resolved_value'
