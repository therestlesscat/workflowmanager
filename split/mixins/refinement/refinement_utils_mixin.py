"""
Refinement utility methods

Mixin for WorkflowProcessor class.
Contains methods: _select_prompts_to_refine, _refine_prompts, _select_video_prompt_types, _refine_video_prompts, _construct_refinement_prompt, _construct_refinement_prompt_legacy, _construct_video_refinement_prompt
NO LOGIC CHANGES - exact copy of original code
"""

from typing import Dict, List, Optional, Any

class RefinementUtilsMixin:
    """Mixin class containing refinement utility methods."""

    def _select_prompts_to_refine(self, prompts: dict) -> list:
        """Let user select which prompts to refine (multi-select)."""
        model_info = [
            ("SORA_2_A", "SORA 2 — A (Cinematic)"),
            ("SORA_1_A", "SORA 1 — A (Stability-Focused)"),
            ("PHOENIX_1_0_A", "PHOENIX 1.0 — A (Filmic Depth)"),
            ("LEONARDO_ANIME_XL_A", "LEONARDO Anime XL — A (Vivid Realism)"),
            ("MIDJOURNEY_A", "MIDJOURNEY — A (Cinematic)"),
            ("MIDJOURNEY_B", "MIDJOURNEY — B (Structured Stability)")
        ]

        # Show available prompts
        self.logger.info("\n" + "="*80)
        self.logger.info("Select prompts to refine (e.g., '1,3,5' or '1 3 5'):")
        self.logger.info("="*80)

        available_models = []
        for i, (model_key, model_name) in enumerate(model_info, 1):
            if model_key in prompts:
                self.logger.info(f"  {i}. {model_name}")
                available_models.append(model_key)

        # Get user selection
        while True:
            try:
                selection = input("\nYour selection (or 'c' to cancel): ").strip()
                if selection.lower() == 'c':
                    return []

                # Parse comma or space separated numbers
                if ',' in selection:
                    parts = selection.split(',')
                else:
                    parts = selection.split()

                indices = [int(x.strip()) for x in parts]

                # Validate indices
                if all(1 <= idx <= len(available_models) for idx in indices):
                    selected = [available_models[idx - 1] for idx in indices]
                    self.logger.info(f"✓ Selected: {', '.join([model_info[available_models.index(m)][1] for m in selected])}")
                    return selected
                else:
                    self.logger.error(f"Invalid selection. Please choose numbers between 1 and {len(available_models)}")
            except ValueError:
                self.logger.error("Invalid format. Please enter numbers separated by commas or spaces (e.g., '1,3,5' or '1 3 5')")


    def _refine_prompts(self, execution: dict, current_prompts: dict, selected_models: list, refinement: str) -> dict:
        """Refine specific prompts based on user feedback."""
        # Build a refinement prompt
        refinement_prompt = self._construct_refinement_prompt(
            execution,
            current_prompts,
            selected_models,
            refinement
        )

        # Call API (full request/response will be logged by the provider when --verbose is enabled)
        messages = [
            {"role": "system", "content": "You are an AI that processes JSON requests to refine image generation prompts. Parse the JSON request, apply the user's requested change while maintaining model-specific requirements and scene context, and respond with a JSON object containing the refined prompts."},
            {"role": "user", "content": refinement_prompt}
        ]

        # Get response format schema for prompts
        response_format = {
            "type": "json_schema",
            "json_schema": {
                "name": "prompt_refinement_response",
                "strict": True,
                "schema": {
                    "type": "object",
                    "properties": {
                        "prompts": {
                            "type": "object",
                            "properties": {},
                            "required": [],
                            "additionalProperties": {"type": "string"}
                        }
                    },
                    "required": ["prompts"],
                    "additionalProperties": False
                }
            }
        }

        content_str = self.ai_provider.call_api(messages, response_format=response_format, cancel_event=None)
        response = self._parse_json_response(content_str)

        # Extract refined prompts
        if 'prompts' in response:
            refined = response['prompts']

            # Validate character limits if specified in feedback
            import re
            char_limit_match = re.search(r'(\d+)\s*character', refinement, re.IGNORECASE)
            if char_limit_match:
                limit = int(char_limit_match.group(1))
                self.logger.info(f"\n📏 Validating character limit: {limit} chars")
                for model_key, prompt_text in refined.items():
                    actual_length = len(prompt_text)
                    if actual_length > limit:
                        self.logger.warning(f"  ⚠️  {model_key}: {actual_length} chars (EXCEEDS limit by {actual_length - limit})")
                    else:
                        self.logger.info(f"  ✓ {model_key}: {actual_length} chars (within limit)")

            return refined
        else:
            self.logger.error("Refinement response missing 'prompts' field")
            return {}


    def _select_video_prompt_types(self) -> list:
        """Let user select which video prompt types to refine."""
        self.logger.info("\n" + "="*80)
        self.logger.info("Select which prompts to refine:")
        self.logger.info("="*80)
        self.logger.info("  1. Motion 2.0 (4 variants + negative prompt)")
        self.logger.info("  2. Midjourney Animate (2 versions)")
        self.logger.info("  3. Both")

        while True:
            try:
                selection = input("\nYour selection (1-3, or 'c' to cancel): ").strip()
                if selection.lower() == 'c':
                    return []

                choice = int(selection)
                if choice == 1:
                    self.logger.info("✓ Selected: Motion 2.0")
                    return ['motion_2_0']
                elif choice == 2:
                    self.logger.info("✓ Selected: Midjourney Animate")
                    return ['midjourney_animate']
                elif choice == 3:
                    self.logger.info("✓ Selected: Both")
                    return ['motion_2_0', 'midjourney_animate']
                else:
                    self.logger.error("Invalid selection. Please choose 1, 2, or 3")
            except ValueError:
                self.logger.error("Invalid format. Please enter a number (1-3)")


    def _refine_video_prompts(self, execution: dict, current_content: dict, selected_types: list, refinement: str, step: dict) -> dict:
        """Refine specific video prompt types based on user feedback."""
        # Build a refinement prompt using only selected types
        refinement_prompt = self._construct_video_refinement_prompt(
            execution,
            current_content,
            selected_types,
            refinement,
            step
        )

        # Call API
        messages = [
            {"role": "system", "content": "You are an AI that refines video generation prompts. Parse the JSON request, apply the user's requested change while maintaining the original context and rules, and respond with a JSON object containing the refined prompts."},
            {"role": "user", "content": refinement_prompt}
        ]

        # Get response format schema - only include selected types
        response_format_properties = {}
        if 'motion_2_0' in selected_types:
            response_format_properties['motion_2_0'] = {
                "type": "object",
                "properties": {
                    "detailed_technical": {"type": "string"},
                    "detailed_without_technical": {"type": "string"},
                    "simplified_cinematic": {"type": "string"},
                    "negative_prompt": {"type": "string"}
                },
                "required": ["detailed_technical", "detailed_without_technical", "simplified_cinematic", "negative_prompt"],
                "additionalProperties": False
            }
        if 'midjourney_animate' in selected_types:
            response_format_properties['midjourney_animate'] = {
                "type": "object",
                "properties": {
                    "cinematic_description": {"type": "string"},
                    "structured_template": {"type": "string"}
                },
                "required": ["cinematic_description", "structured_template"],
                "additionalProperties": False
            }

        response_format = {
            "type": "json_schema",
            "json_schema": {
                "name": "video_prompts_refinement",
                "strict": True,
                "schema": {
                    "type": "object",
                    "properties": response_format_properties,
                    "required": selected_types,
                    "additionalProperties": False
                }
            }
        }

        content_str = self.ai_provider.call_api(messages, response_format=response_format, cancel_event=None)
        response = self._parse_json_response(content_str)

        return response


    def _construct_refinement_prompt(self, execution: dict, current_prompts: dict, selected_models: list, refinement: str) -> str:
        """Build a JSON structured request for refining specific model prompts using full original context."""
        # Get stored metadata from initial generation
        metadata = self.user_inputs.get('_per_model_metadata')
        if not metadata:
            # Fallback for legacy or non-per-model prompts
            return self._construct_refinement_prompt_legacy(execution, current_prompts, selected_models, refinement)

        prompt_structure = metadata['prompt_structure']
        resolved_dynamic_input = metadata['resolved_dynamic_input']
        models = prompt_structure['models']

        # Build structured JSON request
        request_data = {
            "task": "refine_prompts",
            "instruction": "Refine the following prompts based on the user's requested change. Use the original generation rules and scene context to guide your refinement.",
            "user_change_request": refinement,
            "models_to_refine": []
        }

        # Add global context if present
        if 'global_context' in prompt_structure:
            request_data["global_rules"] = prompt_structure['global_context']

        # For each selected model, provide full original context
        for model_key in selected_models:
            if model_key not in models or model_key not in current_prompts:
                continue

            model_config = models[model_key]

            model_data = {
                "model_key": model_key,
                "original_generation_rules": model_config['static_prompt'],
                "original_scene_context": resolved_dynamic_input,
                "scene_application_instruction": model_config['dynamic_prompt'],
                "current_prompt": current_prompts[model_key],
                "current_length": len(current_prompts[model_key])
            }

            # Add max_length constraint if specified
            if 'max_length' in model_config:
                model_data["max_length"] = model_config['max_length']
                model_data["length_requirement"] = f"The refined prompt MUST NOT exceed {model_config['max_length']} characters. This is a hard constraint that must be enforced."

            request_data["models_to_refine"].append(model_data)

        # Convert to formatted JSON string
        full_prompt = "You will receive a JSON request with all the information needed to refine prompts.\n\n"
        full_prompt += "REQUEST:\n"
        full_prompt += json.dumps(request_data, indent=2, ensure_ascii=False)

        return full_prompt


    def _construct_refinement_prompt_legacy(self, execution: dict, current_prompts: dict, selected_models: list, refinement: str) -> str:
        """Fallback refinement prompt for legacy or non-per-model structures."""
        prompt = "TASK: Refine the following prompts based on user feedback.\n\n"
        prompt += "USER'S REQUESTED CHANGE:\n"
        prompt += "="*80 + "\n"
        prompt += f"{refinement}\n"
        prompt += "="*80 + "\n\n"

        prompt += "CURRENT PROMPTS TO REFINE:\n"
        prompt += "="*80 + "\n\n"

        for model_key in selected_models:
            if model_key in current_prompts:
                current_length = len(current_prompts[model_key])
                prompt += f"--- {model_key} (Current: {current_length} chars) ---\n"
                prompt += current_prompts[model_key] + "\n\n"

        prompt += "="*80 + "\n"
        prompt += "OUTPUT FORMAT\n"
        prompt += "="*80 + "\n\n"
        prompt += "Return a JSON object with the refined prompts:\n"
        prompt += "{\n"
        prompt += '  "prompts": {\n'
        for i, model_key in enumerate(selected_models):
            comma = "," if i < len(selected_models) - 1 else ""
            prompt += f'    "{model_key}": "refined prompt text here"{comma}\n'
        prompt += "  }\n"
        prompt += "}\n"

        return prompt


    def _construct_video_refinement_prompt(self, execution: dict, current_content: dict, selected_types: list, refinement: str, step: dict) -> str:
        """Build a JSON structured request for refining video prompts using full original context."""
        step_id = step.get('step_id') if step else None

        # Resolve dynamic input to get original context
        dynamic_input = execution.get('dynamic_input', {})
        resolved_dynamic_input = {}
        for key, value in dynamic_input.items():
            if isinstance(value, dict) and '$ref' in value:
                resolved_value = self._resolve_reference(value, current_step_id=step_id)
                resolved_dynamic_input[key] = resolved_value
            else:
                resolved_dynamic_input[key] = value

        # Build structured JSON request
        request_data = {
            "task": "refine_video_prompts",
            "instruction": "Refine the following video prompts based on the user's requested change while maintaining the original generation rules and context.",
            "user_change_request": refinement,
            "types_to_refine": selected_types
        }

        # Add original image analysis context
        if 'image_analysis' in resolved_dynamic_input:
            request_data["original_image_analysis"] = {
                k.replace('image_analysis.', ''): v
                for k, v in resolved_dynamic_input.items()
                if k.startswith('image_analysis.')
            }

        # Add Motion 2.0 refinement context if selected
        if 'motion_2_0' in selected_types and 'motion_2_0' in current_content:
            prompt_structure = execution['prompt_structure']
            motion_config = prompt_structure.get('motion_2_0', {})

            motion_data = {
                "original_generation_rules": motion_config.get('static_prompt', ''),
                "current_prompts": current_content['motion_2_0']
            }

            # Add max_length constraints if specified
            if 'max_length' in motion_config:
                max_lengths = motion_config['max_length']
                motion_data["max_length"] = max_lengths
                length_requirements = []
                for field, limit in max_lengths.items():
                    length_requirements.append(f"{field}: MUST NOT exceed {limit} characters")
                motion_data["length_requirement"] = "Character limits (hard constraints): " + "; ".join(length_requirements)

            request_data["motion_2_0"] = motion_data

        # Add Midjourney Animate refinement context if selected
        if 'midjourney_animate' in selected_types and 'midjourney_animate' in current_content:
            prompt_structure = execution['prompt_structure']
            mj_config = prompt_structure.get('midjourney_animate', {})

            mj_data = {
                "original_generation_rules": mj_config.get('static_prompt', ''),
                "current_prompts": current_content['midjourney_animate']
            }

            # Add max_length constraints if specified
            if 'max_length' in mj_config:
                max_lengths = mj_config['max_length']
                mj_data["max_length"] = max_lengths
                length_requirements = []
                for field, limit in max_lengths.items():
                    length_requirements.append(f"{field}: MUST NOT exceed {limit} characters")
                mj_data["length_requirement"] = "Character limits (hard constraints): " + "; ".join(length_requirements)

            request_data["midjourney_animate"] = mj_data

        # Build full prompt
        full_prompt = "You will receive a JSON request with all the information needed to refine video prompts.\n\n"
        full_prompt += "REQUEST:\n"
        full_prompt += json.dumps(request_data, indent=2, ensure_ascii=False)

        return full_prompt


