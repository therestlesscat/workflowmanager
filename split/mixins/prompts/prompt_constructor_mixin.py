"""
Prompt construction

Mixin for WorkflowProcessor class.
Contains methods: _construct_prompt, _construct_video_prompt, _construct_per_model_prompt
NO LOGIC CHANGES - exact copy of original code
"""

from typing import Dict, List, Optional, Any

class PromptConstructorMixin:
    """Mixin class containing prompt construction."""

    def _construct_prompt(self, execution: Dict, step_id: str = None) -> str:
        """Construct the complete prompt from static, dynamic, and rules components."""
        prompt_structure = execution['prompt_structure']
        dynamic_input = execution.get('dynamic_input', {})

        # Check if this uses the new per-model structure (step 2)
        if 'models' in prompt_structure:
            return self._construct_per_model_prompt(execution, prompt_structure, dynamic_input, step_id=step_id)

        # Check if this uses video prompt structure (step 3)
        if 'motion_2_0' in prompt_structure or 'midjourney_animate' in prompt_structure:
            return self._construct_video_prompt(execution, prompt_structure, dynamic_input, step_id=step_id)

        # Legacy single prompt structure
        # Resolve any $ref references in dynamic_input first
        resolved_dynamic_input = {}
        for key, value in dynamic_input.items():
            if isinstance(value, dict) and '$ref' in value:
                # This is a reference to a previous step's output
                resolved_value = self._resolve_reference(value, current_step_id=step_id)
                resolved_dynamic_input[key] = resolved_value
                self.logger.debug(f"Resolved $ref for '{key}': {resolved_value}")
            elif isinstance(value, str) and value.startswith('{') and value.endswith('}'):
                # This is a template reference to user_inputs - resolve it now
                lookup_key = value.strip('{}')
                resolved_value = self.user_inputs.get(lookup_key)
                if resolved_value is not None:
                    resolved_dynamic_input[key] = resolved_value
                    self.logger.debug(f"Resolved template reference '{key}': {lookup_key} -> {resolved_value}")
                else:
                    # Try with user_selected_ prefix
                    resolved_value = self.user_inputs.get(f"user_selected_{lookup_key}")
                    if resolved_value is not None:
                        resolved_dynamic_input[key] = resolved_value
                        self.logger.debug(f"Resolved template reference '{key}' with prefix: user_selected_{lookup_key} -> {resolved_value}")
                    else:
                        # Store raw value if not found
                        resolved_dynamic_input[key] = value
                        self.logger.warning(f"Could not resolve template reference '{key}': {value}")
            elif isinstance(value, str):
                # This is a plain string value
                resolved_dynamic_input[key] = value
            elif isinstance(value, dict) and key == 'selected_idea':
                # Special handling for selected_idea structure
                # Build it from selected_concept and selected_idea in user_inputs
                selected_concept = self.user_inputs.get('selected_concept', {})
                selected_idea = self.user_inputs.get('selected_idea', {})

                resolved_dynamic_input[key] = {
                    'aesthetic_title': selected_concept.get('aesthetic_title', ''),
                    'aesthetic_description': selected_concept.get('aesthetic_description', ''),
                    'aesthetic_emotional_summary': selected_concept.get('aesthetic_emotional_summary', ''),
                    'idea': selected_idea
                }
                self.logger.debug(f"Built structured selected_idea with aesthetic context")
            else:
                resolved_dynamic_input[key] = value

        # Extract template variables from dynamic prompt
        required_keys = self._extract_template_variables(prompt_structure['dynamic_prompt'])
        self.logger.debug(f"Template variables required: {required_keys}")

        # Build values for template substitution (nested structure for format())
        flat_values = {}
        for template_var in required_keys:
            value = None

            # First check if this variable was resolved from dynamic_input
            if template_var in resolved_dynamic_input:
                value = resolved_dynamic_input[template_var]
                self.logger.debug(f"Using resolved value for '{template_var}': {value}")
            # Try to find the value in user_inputs
            elif template_var in self.user_inputs:
                value = self.user_inputs.get(template_var)
            # If not found directly, try with user_selected_ prefix
            elif f"user_selected_{template_var}" in self.user_inputs:
                value = self.user_inputs.get(f"user_selected_{template_var}")
            # Check legacy dynamic_input mapping format
            elif template_var in dynamic_input:
                mapped_key = dynamic_input[template_var]
                if isinstance(mapped_key, str):
                    mapped_key = mapped_key.strip('{}')
                    value = self.user_inputs.get(mapped_key)

            if value is None:
                raise ValueError(f"Missing required input for template variable: {template_var}")

            # Store the raw value
            flat_values[template_var] = value

            # Log the value being used (truncate if too long)
            value_preview = str(value)[:200] if value else "None"
            self.logger.debug(f"Template variable '{template_var}' = {value_preview}...")

        # Format the dynamic prompt with all values
        dynamic_prompt = self._format_template_with_values(prompt_structure['dynamic_prompt'], flat_values)
        self.logger.debug(f"Formatted dynamic prompt: {dynamic_prompt[:500]}...")
        full_prompt = f"{prompt_structure['static_prompt']}\n\n"
        full_prompt += f"{dynamic_prompt}\n\n"
        if 'rules' in prompt_structure:
            full_prompt += "Rules:\n" + "\n".join(f"- {rule}" for rule in prompt_structure['rules']) + "\n\n"
        if 'output_format' in prompt_structure:
            full_prompt += "Please provide the response in the following format:\n"
            full_prompt += json.dumps(prompt_structure['output_format'], indent=2)
        return full_prompt


    def _construct_video_prompt(self, execution: Dict, prompt_structure: Dict, dynamic_input: Dict, step_id: str = None) -> str:
        """Construct a JSON structured request for video prompt generation (step 3)."""
        # Resolve all $ref references in dynamic_input
        resolved_dynamic_input = {}
        for key, value in dynamic_input.items():
            if isinstance(value, dict) and '$ref' in value:
                resolved_value = self._resolve_reference(value, current_step_id=step_id)
                resolved_dynamic_input[key] = resolved_value
                self.logger.debug(f"Resolved $ref for '{key}': {resolved_value}")
            elif isinstance(value, str) and value.startswith('{') and value.endswith('}'):
                # This is a template reference to user_inputs - resolve it now
                lookup_key = value.strip('{}')
                resolved_value = self.user_inputs.get(lookup_key) or self.user_inputs.get(f"user_selected_{lookup_key}")
                if resolved_value is not None:
                    resolved_dynamic_input[key] = resolved_value
                    self.logger.debug(f"Resolved template reference '{key}': {lookup_key} -> {resolved_value}")
                else:
                    resolved_dynamic_input[key] = value
                    self.logger.warning(f"Could not resolve template reference '{key}': {value}")
            else:
                resolved_dynamic_input[key] = value

        # Build structured JSON request
        request_data = {
            "task": "generate_video_prompts",
            "instruction": "Generate Motion 2.0 and Midjourney Animate prompts for video generation based on image analysis.",
        }

        # Check if this is a rerun after validation with feedback
        validation_feedback = self.user_inputs.get('validation_rerun_feedback')
        if validation_feedback:
            # Get selected prompts to refine
            selected_prompts = self.user_inputs.get('validation_selected_prompts', [])

            # Include only the selected prompts in the rerun context
            original_motion = self.user_inputs.get('original_motion_2_0', {})
            shortened_motion = self.user_inputs.get('shortened_motion_2_0', {})

            # Filter to only selected prompts
            selected_original = {k: v for k, v in original_motion.items() if k in selected_prompts}
            selected_shortened = {k: v for k, v in shortened_motion.items() if k in selected_prompts}

            request_data["rerun_context"] = {
                "selected_prompts_to_regenerate": selected_prompts,
                "original_versions": selected_original,
                "shortened_versions": selected_shortened,
                "user_feedback": validation_feedback,
                "instruction": f"The user has selected {len(selected_prompts)} prompt(s) to regenerate: {', '.join(selected_prompts)}. They have reviewed both the original and shortened versions and provided feedback. Generate new versions of ONLY the selected prompts based on their feedback. Focus on incorporating their suggestions while maintaining quality."
            }

            self.logger.info(f"\n{'─'*80}")
            self.logger.info("🔄 RERUN WITH VALIDATION FEEDBACK")
            self.logger.info(f"{'─'*80}")
            self.logger.info(f"Selected prompts: {', '.join(selected_prompts)}")
            self.logger.info(f"User feedback: {validation_feedback}\n")

        # Add global context if present
        if 'global_context' in prompt_structure:
            request_data["global_rules"] = prompt_structure['global_context']

        # Add Motion 2.0 section if present
        if 'motion_2_0' in prompt_structure:
            motion_config = prompt_structure['motion_2_0']
            motion_data = {
                "generation_rules": motion_config['static_prompt']
            }

            # Resolve dynamic prompt with input values
            dynamic_prompt = motion_config['dynamic_prompt']
            for key, val in resolved_dynamic_input.items():
                placeholder = '{' + key + '}'
                if placeholder in dynamic_prompt:
                    dynamic_prompt = dynamic_prompt.replace(placeholder, str(val))

            motion_data["context"] = dynamic_prompt

            # Add max_length constraints if specified
            if 'max_length' in motion_config:
                max_lengths = motion_config['max_length']
                motion_data["max_length"] = max_lengths

                # Strong character limit instructions with per-field warnings
                warning = f"{'='*80}\n"
                warning += "⚠️  CRITICAL: CHARACTER LIMITS ⚠️\n"
                for field, limit in max_lengths.items():
                    warning += f"   {field}: MAXIMUM {limit} characters\n"
                warning += "COUNT CHARACTERS as you write each field. Stop before limits.\n"
                warning += f"{'='*80}\n\n"

                reminder = f"{'─'*80}\n"
                reminder += "⚠️  REMINDER: CHARACTER LIMITS FOR EACH FIELD ⚠️\n\n"
                for field, limit in max_lengths.items():
                    reminder += f"• {field}: MAXIMUM {limit} characters\n"
                reminder += "\nBEFORE submitting your response:\n"
                reminder += "1. Count characters in EACH field separately\n"
                reminder += "2. If any field is over its limit, REWRITE that field using:\n"
                reminder += "   • Shorter sentences (remove filler words)\n"
                reminder += "   • Active voice instead of passive\n"
                reminder += "   • Concrete nouns instead of abstract descriptions\n"
                reminder += "   • Remove redundant adjectives\n"
                reminder += "3. Keep ALL technical details and key information\n"
                reminder += "4. DO NOT truncate or crop - rewrite to be concise\n\n"
                reminder += "Example: Instead of 'The scene features a beautiful, serene atmosphere with gentle movements'\n"
                reminder += "         Write: 'Serene scene with gentle motion'\n"
                reminder += f"{'─'*80}"

                motion_data["length_requirement"] = warning + reminder

            request_data["motion_2_0"] = motion_data

        # Add Midjourney Animate section if present
        if 'midjourney_animate' in prompt_structure:
            mj_config = prompt_structure['midjourney_animate']
            mj_data = {
                "generation_rules": mj_config['static_prompt']
            }

            # Resolve dynamic prompt with input values
            dynamic_prompt = mj_config['dynamic_prompt']
            for key, val in resolved_dynamic_input.items():
                placeholder = '{' + key + '}'
                if placeholder in dynamic_prompt:
                    dynamic_prompt = dynamic_prompt.replace(placeholder, str(val))

            mj_data["context"] = dynamic_prompt

            # Add max_length constraints if specified
            if 'max_length' in mj_config:
                max_lengths = mj_config['max_length']
                mj_data["max_length"] = max_lengths

                # Strong character limit instructions with per-field warnings
                warning = f"{'='*80}\n"
                warning += "⚠️  CRITICAL: CHARACTER LIMITS ⚠️\n"
                for field, limit in max_lengths.items():
                    warning += f"   {field}: MAXIMUM {limit} characters\n"
                warning += "COUNT CHARACTERS as you write each field. Stop before limits.\n"
                warning += f"{'='*80}\n\n"

                reminder = f"{'─'*80}\n"
                reminder += "⚠️  REMINDER: CHARACTER LIMITS FOR EACH FIELD ⚠️\n\n"
                for field, limit in max_lengths.items():
                    reminder += f"• {field}: MAXIMUM {limit} characters\n"
                reminder += "\nBEFORE submitting your response:\n"
                reminder += "1. Count characters in EACH field separately\n"
                reminder += "2. If any field is over its limit, REWRITE that field using:\n"
                reminder += "   • Shorter sentences (remove filler words)\n"
                reminder += "   • Active voice instead of passive\n"
                reminder += "   • Concrete nouns instead of abstract descriptions\n"
                reminder += "   • Remove redundant adjectives\n"
                reminder += "3. Keep ALL technical details and key information\n"
                reminder += "4. DO NOT truncate or crop - rewrite to be concise\n\n"
                reminder += "Example: Instead of 'The scene features a beautiful, serene atmosphere with gentle movements'\n"
                reminder += "         Write: 'Serene scene with gentle motion'\n"
                reminder += f"{'─'*80}"

                mj_data["length_requirement"] = warning + reminder

            request_data["midjourney_animate"] = mj_data

        # Build full prompt
        full_prompt = "You will receive a JSON request with all the information needed to generate video prompts.\n\n"
        full_prompt += "REQUEST:\n"
        full_prompt += json.dumps(request_data, indent=2, ensure_ascii=False)

        return full_prompt


    def _construct_per_model_prompt(self, execution: Dict, prompt_structure: Dict, dynamic_input: Dict, step_id: str = None) -> str:
        """Construct a JSON structured request for per-model generation (step 2)."""
        # Resolve all $ref references in dynamic_input
        resolved_dynamic_input = {}
        for key, value in dynamic_input.items():
            if isinstance(value, dict) and '$ref' in value:
                resolved_value = self._resolve_reference(value, current_step_id=step_id)
                resolved_dynamic_input[key] = resolved_value
                self.logger.debug(f"Resolved $ref for '{key}': {resolved_value}")
            elif isinstance(value, str) and value.startswith('{') and value.endswith('}'):
                # This is a template reference to user_inputs - resolve it now
                lookup_key = value.strip('{}')
                resolved_value = self.user_inputs.get(lookup_key) or self.user_inputs.get(f"user_selected_{lookup_key}")
                if resolved_value is not None:
                    resolved_dynamic_input[key] = resolved_value
                    self.logger.debug(f"Resolved template reference '{key}': {lookup_key} -> {resolved_value}")
                else:
                    resolved_dynamic_input[key] = value
                    self.logger.warning(f"Could not resolve template reference '{key}': {value}")
            else:
                resolved_dynamic_input[key] = value

        # Build structured JSON request
        request_data = {
            "task": "generate_model_prompts",
            "instruction": "Generate optimized image generation prompts for 6 different AI models. Each model has specific requirements and the same scene context.",
            "scene_context": resolved_dynamic_input,
            "models": []
        }

        # Add global context if present
        if 'global_context' in prompt_structure:
            request_data["global_rules"] = prompt_structure['global_context']

        # Build per-model data
        models = prompt_structure['models']
        for model_key, model_config in models.items():
            model_data = {
                "model_key": model_key,
                "generation_rules": model_config['static_prompt'],
                "scene_application_instruction": model_config['dynamic_prompt']
            }

            # Add max_length constraint if specified
            if 'max_length' in model_config:
                max_len = model_config['max_length']
                model_data["max_length"] = max_len

                # Strong character limit instructions with examples
                model_data["length_requirement"] = (
                    f"{'='*80}\n"
                    f"⚠️  CRITICAL: CHARACTER LIMIT = {max_len} CHARACTERS ⚠️\n"
                    f"Your response MUST be under {max_len} characters total.\n"
                    f"COUNT CHARACTERS as you write. Stop before reaching {max_len}.\n"
                    f"{'='*80}\n\n"
                    "BEFORE submitting your response:\n"
                    f"1. Count the total characters in your prompt\n"
                    f"2. If over {max_len}, REWRITE using:\n"
                    "   • Shorter sentences (remove filler words)\n"
                    "   • Active voice instead of passive\n"
                    "   • Concrete nouns instead of abstract descriptions\n"
                    "   • Remove redundant adjectives\n"
                    "3. Keep ALL technical details and key information\n"
                    "4. DO NOT truncate or crop - rewrite to be concise\n\n"
                    "Example: Instead of 'The scene features a beautiful, serene atmosphere with gentle movements'\n"
                    "         Write: 'Serene scene with gentle motion'\n"
                    f"{'─'*80}\n"
                    f"⚠️  REMINDER: MAXIMUM {max_len} CHARACTERS ⚠️"
                )

            request_data["models"].append(model_data)

        # Convert to formatted JSON string
        full_prompt = "You will receive a JSON request with all the information needed to generate prompts.\n\n"
        full_prompt += "REQUEST:\n"
        full_prompt += json.dumps(request_data, indent=2)

        # Store per-model metadata for refinement use
        self.user_inputs['_per_model_metadata'] = {
            'prompt_structure': prompt_structure,
            'resolved_dynamic_input': resolved_dynamic_input
        }

        return full_prompt


