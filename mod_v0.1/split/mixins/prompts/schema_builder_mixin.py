"""
Response format schema building

Mixin for WorkflowProcessor class.
Contains methods: _get_response_format_schema
NO LOGIC CHANGES - exact copy of original code
"""

from typing import Dict, List, Optional, Any

class SchemaBuilderMixin:
    """Mixin class containing response format schema building."""

    def _get_response_format_schema(self, execution: Dict) -> Optional[Dict]:
        """Get the response format schema for structured JSON output."""
        prompt_structure = execution.get('prompt_structure', {})

        # Check if this is a per-model prompt execution (step2)
        if 'models' in prompt_structure:
            models = prompt_structure['models']

            # Build properties with maxLength constraints if specified
            prompt_properties = {}
            for model_key in ["SORA_2_A", "SORA_1_A", "PHOENIX_1_0_A", "LEONARDO_ANIME_XL_A", "MIDJOURNEY_A", "MIDJOURNEY_B"]:
                prop = {"type": "string"}
                # Check if this model has max_length defined
                if model_key in models and 'max_length' in models[model_key]:
                    prop["maxLength"] = models[model_key]['max_length']
                prompt_properties[model_key] = prop

            # Define schema for prompts response
            return {
                "type": "json_schema",
                "json_schema": {
                    "name": "model_prompts_response",
                    "strict": True,
                    "schema": {
                        "type": "object",
                        "properties": {
                            "prompts": {
                                "type": "object",
                                "properties": prompt_properties,
                                "required": ["SORA_2_A", "SORA_1_A", "PHOENIX_1_0_A", "LEONARDO_ANIME_XL_A", "MIDJOURNEY_A", "MIDJOURNEY_B"],
                                "additionalProperties": False
                            }
                        },
                        "required": ["prompts"],
                        "additionalProperties": False
                    }
                }
            }

        # Check if this is a video prompt execution (step3 execution[2])
        has_motion_2_0 = 'motion_2_0' in prompt_structure
        has_midjourney_animate = 'midjourney_animate' in prompt_structure

        if has_motion_2_0 or has_midjourney_animate:
            response_properties = {}
            required_fields = []

            if has_motion_2_0:
                motion_config = prompt_structure['motion_2_0']
                motion_props = {}

                # Build properties without maxLength constraints
                # max_length is used in prompt text only, not schema enforcement
                for field in ["detailed_technical", "detailed_without_technical", "simplified_cinematic", "negative_prompt"]:
                    motion_props[field] = {"type": "string"}

                response_properties['motion_2_0'] = {
                    "type": "object",
                    "properties": motion_props,
                    "required": ["detailed_technical", "detailed_without_technical", "simplified_cinematic", "negative_prompt"],
                    "additionalProperties": False
                }
                required_fields.append('motion_2_0')

            if has_midjourney_animate:
                mj_config = prompt_structure['midjourney_animate']
                mj_props = {}

                # Build properties without maxLength constraints
                # max_length is used in prompt text only, not schema enforcement
                for field in ["cinematic_description", "structured_template"]:
                    mj_props[field] = {"type": "string"}

                response_properties['midjourney_animate'] = {
                    "type": "object",
                    "properties": mj_props,
                    "required": ["cinematic_description", "structured_template"],
                    "additionalProperties": False
                }
                required_fields.append('midjourney_animate')

            return {
                "type": "json_schema",
                "json_schema": {
                    "name": "video_prompts_response",
                    "strict": True,
                    "schema": {
                        "type": "object",
                        "properties": response_properties,
                        "required": required_fields,
                        "additionalProperties": False
                    }
                }
            }

        # Check if this is step4 (text creation with text_sets)
        output_format = prompt_structure.get('output_format', {})
        if 'text_sets' in output_format:
            return {
                "type": "json_schema",
                "json_schema": {
                    "name": "text_sets_response",
                    "strict": True,
                    "schema": {
                        "type": "object",
                        "properties": {
                            "text_sets": {
                                "type": "array",
                                "items": {
                                    "type": "object",
                                    "properties": {
                                        "set_id": {"type": "string"},
                                        "paragraphs": {
                                            "type": "array",
                                            "items": {
                                                "type": "object",
                                                "properties": {
                                                    "paragraph_id": {"type": "integer"},
                                                    "type": {"type": "string", "enum": ["addressed", "non_addressed"]},
                                                    "sentences": {
                                                        "type": "array",
                                                        "items": {"type": "string"}
                                                    }
                                                },
                                                "required": ["paragraph_id", "type", "sentences"],
                                                "additionalProperties": False
                                            }
                                        }
                                    },
                                    "required": ["set_id", "paragraphs"],
                                    "additionalProperties": False
                                }
                            }
                        },
                        "required": ["text_sets"],
                        "additionalProperties": False
                    }
                }
            }

        # Check if this is step5 (caption creation with titles and descriptions)
        if 'titles' in output_format and 'descriptions' in output_format:
            return {
                "type": "json_schema",
                "json_schema": {
                    "name": "captions_response",
                    "strict": True,
                    "schema": {
                        "type": "object",
                        "properties": {
                            "titles": {
                                "type": "array",
                                "items": {"type": "string"}
                            },
                            "descriptions": {
                                "type": "array",
                                "items": {
                                    "type": "object",
                                    "properties": {
                                        "text": {"type": "string"},
                                        "emojis": {"type": "string"}
                                    },
                                    "required": ["text", "emojis"],
                                    "additionalProperties": False
                                }
                            }
                        },
                        "required": ["titles", "descriptions"],
                        "additionalProperties": False
                    }
                }
            }

        # Check if this is step7 (color themes with font/stroke/shadow)
        if 'themes' in output_format and isinstance(output_format.get('themes'), list):
            # Check if themes contain options with color properties
            theme_example = output_format['themes'][0] if output_format['themes'] else {}
            if 'options' in theme_example:
                return {
                    "type": "json_schema",
                    "json_schema": {
                        "name": "color_themes_response",
                        "strict": True,
                        "schema": {
                            "type": "object",
                            "properties": {
                                "themes": {
                                    "type": "array",
                                    "items": {
                                        "type": "object",
                                        "properties": {
                                            "theme_name": {"type": "string"},
                                            "options": {
                                                "type": "array",
                                                "items": {
                                                    "type": "object",
                                                    "properties": {
                                                        "font_name": {"type": "string"},
                                                        "text_color": {"type": "string"},
                                                        "stroke_color": {"type": "string"},
                                                        "shadow_color": {"type": "string"},
                                                        "shadow_opacity": {"type": "number"},
                                                        "shadow_angle": {"type": "number"},
                                                        "shadow_distance": {"type": "number"},
                                                        "shadow_size": {"type": "number"},
                                                        "shadow_blur": {"type": "number"}
                                                    },
                                                    "required": ["font_name", "text_color", "stroke_color", "shadow_color", "shadow_opacity", "shadow_angle", "shadow_distance", "shadow_size", "shadow_blur"],
                                                    "additionalProperties": False
                                                }
                                            }
                                        },
                                        "required": ["theme_name", "options"],
                                        "additionalProperties": False
                                    }
                                }
                            },
                            "required": ["themes"],
                            "additionalProperties": False
                        }
                    }
                }

        # Check if this is step6 execution[0] (dynamic music options)
        if 'dynamic_options' in output_format:
            return {
                "type": "json_schema",
                "json_schema": {
                    "name": "dynamic_music_options_response",
                    "strict": True,
                    "schema": {
                        "type": "object",
                        "properties": {
                            "dynamic_options": {
                                "type": "array",
                                "items": {
                                    "type": "object",
                                    "properties": {
                                        "name": {"type": "string"},
                                        "description": {"type": "string"}
                                    },
                                    "required": ["name", "description"],
                                    "additionalProperties": False
                                }
                            }
                        },
                        "required": ["dynamic_options"],
                        "additionalProperties": False
                    }
                }
            }

        # Check if this is step6 execution[1] (both ElevenLabs prompts)
        if 'track_title' in output_format and 'elevenlabs_prompt_technical' in output_format and 'elevenlabs_prompt_theatrical' in output_format:
            return {
                "type": "json_schema",
                "json_schema": {
                    "name": "elevenlabs_prompts_response",
                    "strict": True,
                    "schema": {
                        "type": "object",
                        "properties": {
                            "track_title": {"type": "string"},
                            "elevenlabs_prompt_technical": {"type": "string"},
                            "elevenlabs_prompt_theatrical": {"type": "string"}
                        },
                        "required": ["track_title", "elevenlabs_prompt_technical", "elevenlabs_prompt_theatrical"],
                        "additionalProperties": False
                    }
                }
            }

        # No structured output schema needed
        return None


