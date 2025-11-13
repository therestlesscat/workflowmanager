"""
Prompt Engine - Unified prompt construction module

Handles all prompt construction patterns across steps:
- Static + dynamic prompt combination
- Dynamic input resolution
- Reference resolution
- Template formatting

Extracted from common patterns in all step classes.
"""

from typing import Dict, Any, Callable


class PromptEngine:
    """Handles prompt construction with dynamic input resolution."""

    def __init__(self, resolve_reference_fn: Callable, user_inputs: Dict):
        """
        Initialize prompt engine.

        Args:
            resolve_reference_fn: Function to resolve $ref references
            user_inputs: Shared user_inputs dictionary
        """
        self.resolve_reference = resolve_reference_fn
        self.user_inputs = user_inputs

    # Extracted from common pattern in steps/step*.py
    def build_prompt(self, execution: Dict, current_step_id: str = None) -> str:
        """
        Build complete prompt from execution config.

        Handles three structure types:
        - Single-model: static_prompt + dynamic_prompt at prompt_structure level
        - Multi-model: models dictionary with per-model prompts (Step 2)
        - Multi-prompt: nested prompt types like motion_2_0, midjourney_animate (Step 3)

        Args:
            execution: Execution configuration
            current_step_id: Current step ID for intra-step references

        Returns:
            Complete formatted prompt string
        """
        prompt_structure = execution.get('prompt_structure', {})
        dynamic_input = execution.get('dynamic_input', {})

        # Resolve dynamic inputs first
        resolved_inputs = self.resolve_dynamic_input(dynamic_input, current_step_id)

        # Check if this is a multi-model structure (e.g., Step 2)
        if 'models' in prompt_structure:
            return self._build_multi_model_prompt(prompt_structure, resolved_inputs)

        # Check if this is a multi-prompt structure (e.g., Step 3 with motion_2_0 + midjourney_animate)
        elif self._has_nested_prompts(prompt_structure):
            return self._build_multi_prompt_structure(prompt_structure, resolved_inputs)

        # Default: single-model structure
        else:
            return self._build_single_model_prompt(prompt_structure, resolved_inputs)

    def _has_nested_prompts(self, prompt_structure: Dict) -> bool:
        """
        Check if prompt_structure has nested prompt types.

        Detects structures like:
        - motion_2_0: {static_prompt, dynamic_prompt}
        - midjourney_animate: {static_prompt, dynamic_prompt}

        Returns True if at least 2 nested objects with static_prompt exist.
        """
        nested_count = 0
        for key, value in prompt_structure.items():
            if key in ['global_context', 'static_prompt', 'dynamic_prompt', 'image_input', 'output_format']:
                # Skip known single-level keys
                continue
            if isinstance(value, dict) and 'static_prompt' in value:
                nested_count += 1

        return nested_count >= 2

    def _build_single_model_prompt(self, prompt_structure: Dict, resolved_inputs: Dict) -> str:
        """Build prompt for single-model structure (Steps 1, 3, etc.)."""
        static_prompt = prompt_structure.get('static_prompt', '')
        dynamic_prompt = prompt_structure.get('dynamic_prompt', '')

        # Format dynamic prompt with resolved inputs
        formatted_dynamic = ''
        if dynamic_prompt:
            try:
                # Python's format() doesn't support dots or brackets in placeholder names
                # Convert keys: animation_plan[0].element -> animation_plan_0_element
                safe_inputs = {}
                for k, v in resolved_inputs.items():
                    safe_key = k.replace('[', '_').replace(']', '').replace('.', '_')
                    safe_inputs[safe_key] = v

                # Replace {key[0].with.dots} with {key_0_with_dots} in template
                import re
                def make_safe_placeholder(match):
                    placeholder = match.group(1)
                    safe_placeholder = placeholder.replace('[', '_').replace(']', '').replace('.', '_')
                    return '{' + safe_placeholder + '}'

                template_safe = re.sub(r'\{([^}]+)\}', make_safe_placeholder, dynamic_prompt)
                formatted_dynamic = template_safe.format(**safe_inputs)
            except KeyError as e:
                # Missing key in template
                raise ValueError(f"Missing template variable in dynamic_prompt: {e}")

        # Combine prompts
        if static_prompt and formatted_dynamic:
            return f"{static_prompt}\n\n{formatted_dynamic}"
        elif static_prompt:
            return static_prompt
        else:
            return formatted_dynamic

    def _build_multi_model_prompt(self, prompt_structure: Dict, resolved_inputs: Dict) -> str:
        """
        Build prompt for multi-model structure (Step 2).

        Creates a comprehensive prompt that includes:
        - Global context (if present)
        - Scene information (resolved values from previous steps)
        - Per-model instructions with filled templates

        Args:
            prompt_structure: Prompt structure with 'models' dictionary
            resolved_inputs: Resolved dynamic input values

        Returns:
            Complete formatted prompt string
        """
        parts = []

        # Add global context if present
        if 'global_context' in prompt_structure:
            parts.append(prompt_structure['global_context'])
            parts.append('')  # blank line

        # Add scene information section
        parts.append("="*80)
        parts.append("SCENE INFORMATION (from previous steps):")
        parts.append("="*80)
        parts.append('')

        # Format the resolved inputs in a readable way
        for key, value in resolved_inputs.items():
            # Display key as-is for clarity
            parts.append(f"{key}: {value}")

        parts.append('')
        parts.append("="*80)
        parts.append("GENERATE PROMPTS FOR EACH MODEL:")
        parts.append("="*80)
        parts.append('')

        # Add instructions for each model
        models = prompt_structure.get('models', {})
        for i, (model_key, model_config) in enumerate(models.items()):
            if i > 0:
                parts.append('')
                parts.append('-'*80)
                parts.append('')

            parts.append(f"## {model_key}")
            parts.append('')

            # Add character limit WARNING at the top if specified
            if 'max_length' in model_config:
                max_len = model_config['max_length']
                parts.append("="*80)
                parts.append(f"⚠️  CRITICAL: CHARACTER LIMIT = {max_len} CHARACTERS ⚠️")
                parts.append(f"Your response MUST be under {max_len} characters total.")
                parts.append(f"COUNT CHARACTERS as you write. Stop before reaching {max_len}.")
                parts.append("="*80)
                parts.append('')

            # Add static prompt (instructions)
            if 'static_prompt' in model_config:
                parts.append(model_config['static_prompt'])
                parts.append('')

            # Add dynamic prompt with filled placeholders
            if 'dynamic_prompt' in model_config:
                try:
                    # Python's format() doesn't support dots or brackets in placeholder names
                    # Convert keys: animation_plan[0].element -> animation_plan_0_element
                    safe_inputs = {}
                    for k, v in resolved_inputs.items():
                        safe_key = k.replace('[', '_').replace(']', '').replace('.', '_')
                        safe_inputs[safe_key] = v

                    # Replace {key[0].with.dots} with {key_0_with_dots} in template
                    import re
                    def make_safe_placeholder(match):
                        placeholder = match.group(1)
                        safe_placeholder = placeholder.replace('[', '_').replace(']', '').replace('.', '_')
                        return '{' + safe_placeholder + '}'

                    template = model_config['dynamic_prompt']
                    template_safe = re.sub(r'\{([^}]+)\}', make_safe_placeholder, template)
                    formatted = template_safe.format(**safe_inputs)
                    parts.append(formatted)
                except KeyError as e:
                    raise ValueError(f"Missing template variable in {model_key} dynamic_prompt: {e}")

            # Add character limit REMINDER at the bottom if specified
            if 'max_length' in model_config:
                parts.append('')
                max_len = model_config['max_length']
                parts.append("─"*80)
                parts.append(f"⚠️  REMINDER: MAXIMUM {max_len} CHARACTERS ⚠️")
                parts.append('')
                parts.append("BEFORE submitting your response:")
                parts.append(f"1. Count the total characters in your prompt")
                parts.append(f"2. If over {max_len}, REWRITE using:")
                parts.append("   • Shorter sentences (remove filler words)")
                parts.append("   • Active voice instead of passive")
                parts.append("   • Concrete nouns instead of abstract descriptions")
                parts.append("   • Remove redundant adjectives")
                parts.append("3. Keep ALL technical details and key information")
                parts.append("4. DO NOT truncate or crop - rewrite to be concise")
                parts.append('')
                parts.append(f"Example: Instead of 'The scene features a beautiful, serene atmosphere with gentle movements'")
                parts.append(f"         Write: 'Serene scene with gentle motion'")
                parts.append("─"*80)

        return '\n'.join(parts)

    def _build_multi_prompt_structure(self, prompt_structure: Dict, resolved_inputs: Dict) -> str:
        """
        Build prompt for multi-prompt structure (Step 3).

        Handles structures with multiple prompt types like:
        - motion_2_0: {static_prompt, dynamic_prompt}
        - midjourney_animate: {static_prompt, dynamic_prompt}

        Creates a comprehensive prompt that includes:
        - Global context (if present)
        - Input information (resolved values from previous steps)
        - Per-prompt-type instructions with filled templates

        Args:
            prompt_structure: Prompt structure with nested prompt types
            resolved_inputs: Resolved dynamic input values

        Returns:
            Complete formatted prompt string
        """
        parts = []

        # Add global context if present
        if 'global_context' in prompt_structure:
            parts.append(prompt_structure['global_context'])
            parts.append('')  # blank line

        # Add input information section
        parts.append("="*80)
        parts.append("INPUT INFORMATION (from previous steps):")
        parts.append("="*80)
        parts.append('')

        # Format the resolved inputs in a readable way
        for key, value in resolved_inputs.items():
            # Display key as-is for clarity
            if isinstance(value, str):
                # Truncate very long values
                display_value = value[:200] + "..." if len(value) > 200 else value
            else:
                display_value = str(value)[:200]
            parts.append(f"{key}: {display_value}")

        parts.append('')
        parts.append("="*80)
        parts.append("GENERATE PROMPTS FOR EACH TYPE:")
        parts.append("="*80)
        parts.append('')

        # Find and process nested prompt structures
        prompt_types = []
        for key, value in prompt_structure.items():
            if key in ['global_context', 'static_prompt', 'dynamic_prompt', 'image_input', 'output_format']:
                continue
            if isinstance(value, dict) and 'static_prompt' in value:
                prompt_types.append((key, value))

        # Add instructions for each prompt type
        for i, (prompt_type, config) in enumerate(prompt_types):
            if i > 0:
                parts.append('')
                parts.append('-'*80)
                parts.append('')

            parts.append(f"## {prompt_type.upper().replace('_', ' ')}")
            parts.append('')

            # Add character limit WARNING at the top if specified
            if 'max_length' in config:
                max_lengths = config['max_length']
                if isinstance(max_lengths, dict):
                    parts.append("="*80)
                    parts.append("⚠️  CRITICAL: CHARACTER LIMITS ⚠️")
                    for field, limit in max_lengths.items():
                        parts.append(f"   {field}: MAXIMUM {limit} characters")
                    parts.append("COUNT CHARACTERS as you write each field. Stop before limits.")
                    parts.append("="*80)
                    parts.append('')
                else:
                    parts.append("="*80)
                    parts.append(f"⚠️  CRITICAL: CHARACTER LIMIT = {max_lengths} CHARACTERS ⚠️")
                    parts.append(f"Your response MUST be under {max_lengths} characters total.")
                    parts.append(f"COUNT CHARACTERS as you write. Stop before reaching {max_lengths}.")
                    parts.append("="*80)
                    parts.append('')

            # Add static prompt (instructions)
            if 'static_prompt' in config:
                parts.append(config['static_prompt'])
                parts.append('')

            # Add dynamic prompt with filled placeholders
            if 'dynamic_prompt' in config:
                try:
                    # Python's format() doesn't support dots or brackets in placeholder names
                    # Convert keys: animation_plan[0].element -> animation_plan_0_element
                    safe_inputs = {}
                    for k, v in resolved_inputs.items():
                        safe_key = k.replace('[', '_').replace(']', '').replace('.', '_')
                        safe_inputs[safe_key] = v

                    # Replace {key[0].with.dots} with {key_0_with_dots} in template
                    import re
                    def make_safe_placeholder(match):
                        placeholder = match.group(1)
                        safe_placeholder = placeholder.replace('[', '_').replace(']', '').replace('.', '_')
                        return '{' + safe_placeholder + '}'

                    template = config['dynamic_prompt']
                    template_safe = re.sub(r'\{([^}]+)\}', make_safe_placeholder, template)
                    formatted = template_safe.format(**safe_inputs)
                    parts.append(formatted)
                except KeyError as e:
                    raise ValueError(f"Missing template variable in {prompt_type} dynamic_prompt: {e}")

            # Add character limit REMINDER at the bottom if specified
            if 'max_length' in config:
                parts.append('')
                max_lengths = config['max_length']

                # Check if it's a dict of field limits or a single value
                if isinstance(max_lengths, dict):
                    parts.append("─"*80)
                    parts.append("⚠️  REMINDER: CHARACTER LIMITS FOR EACH FIELD ⚠️")
                    parts.append('')
                    for field, limit in max_lengths.items():
                        parts.append(f"• {field}: MAXIMUM {limit} characters")
                    parts.append('')
                    parts.append("BEFORE submitting your response:")
                    parts.append("1. Count characters in EACH field separately")
                    parts.append("2. If any field is over its limit, REWRITE that field using:")
                    parts.append("   • Shorter sentences (remove filler words)")
                    parts.append("   • Active voice instead of passive")
                    parts.append("   • Concrete nouns instead of abstract descriptions")
                    parts.append("   • Remove redundant adjectives")
                    parts.append("3. Keep ALL technical details and key information")
                    parts.append("4. DO NOT truncate or crop - rewrite to be concise")
                    parts.append('')
                    parts.append("Example: Instead of 'The scene features a beautiful, serene atmosphere with gentle movements'")
                    parts.append("         Write: 'Serene scene with gentle motion'")
                    parts.append("─"*80)
                else:
                    parts.append("─"*80)
                    parts.append(f"⚠️  REMINDER: MAXIMUM {max_lengths} CHARACTERS ⚠️")
                    parts.append('')
                    parts.append("BEFORE submitting your response:")
                    parts.append(f"1. Count the total characters")
                    parts.append(f"2. If over {max_lengths}, REWRITE using:")
                    parts.append("   • Shorter sentences (remove filler words)")
                    parts.append("   • Active voice instead of passive")
                    parts.append("   • Concrete nouns instead of abstract descriptions")
                    parts.append("   • Remove redundant adjectives")
                    parts.append("3. Keep ALL technical details and key information")
                    parts.append("4. DO NOT truncate or crop - rewrite to be concise")
                    parts.append("─"*80)

        return '\n'.join(parts)

    # Extracted from common pattern in steps/step*.py _resolve_dynamic_input()
    def resolve_dynamic_input(self, dynamic_input: Dict, current_step_id: str = None) -> Dict:
        """
        Resolve dynamic input references to actual values.

        Handles:
        - $ref references to other steps
        - Template variables {variable_name}
        - Special cases (like selected_idea structure)

        Args:
            dynamic_input: Dynamic input configuration
            current_step_id: Current step ID

        Returns:
            Dictionary with resolved values
        """
        resolved = {}

        for key, value in dynamic_input.items():
            if isinstance(value, dict) and '$ref' in value:
                # Resolve reference to another step
                resolved[key] = self.resolve_reference(value, current_step_id)

            elif isinstance(value, str):
                # Template variable reference
                field_name = value.strip('{}')

                # Special handling for selected_idea (Step 2 pattern)
                if key == 'selected_idea':
                    resolved[key] = self._build_selected_idea_structure()
                else:
                    resolved[key] = self.user_inputs.get(field_name, value)

            else:
                # Direct value
                resolved[key] = value

        return resolved

    def _build_selected_idea_structure(self) -> Dict:
        """
        Build selected_idea structure with aesthetic context.

        This is a special case needed by Step 2 to include aesthetic details
        with the selected idea.
        """
        selected_concept = self.user_inputs.get('selected_concept', {})
        selected_idea = self.user_inputs.get('selected_idea', {})

        return {
            'aesthetic_title': selected_concept.get('aesthetic_title', ''),
            'aesthetic_description': selected_concept.get('aesthetic_description', ''),
            'aesthetic_emotional_summary': selected_concept.get('aesthetic_emotional_summary', ''),
            'idea': selected_idea
        }

    def build_refinement_prompt(
        self,
        current_data: Dict,
        refinement_requests: Dict,
        refinement_history: list,
        task_description: str,
        character_limits: Dict = None
    ) -> str:
        """
        Build a refinement prompt with history context.

        Unified pattern used by Steps 2, 3, 6 for refinement.

        Args:
            current_data: Current prompt/data values
            refinement_requests: Dict of {key: feedback}
            refinement_history: Previous refinement iterations
            task_description: Description of what's being refined (e.g., "Image Generation Prompts")
            character_limits: Optional dict of {key: max_length}

        Returns:
            Complete refinement prompt
        """
        prompt = f"# TASK: Refine {task_description}\n\n"

        # Include refinement history
        if refinement_history:
            prompt += "## REFINEMENT HISTORY\n"
            prompt += "Previous iterations and changes:\n\n"
            for entry in refinement_history:
                prompt += f"### Iteration {entry['iteration']} ({entry['timestamp']})\n"
                # Format depends on structure, but generally show feedback
                if 'refinement_requests' in entry:
                    for key, feedback in entry['refinement_requests'].items():
                        prompt += f"\n**{key}** - Feedback: {feedback}\n"
                elif 'feedback' in entry:
                    prompt += f"Feedback: {entry['feedback']}\n"
            prompt += "\n" + "="*80 + "\n\n"

        # Current data
        prompt += "## CURRENT PROMPTS/DATA\n\n"
        for key, value in current_data.items():
            if isinstance(value, str):
                preview = value[:200] + "..." if len(value) > 200 else value
                prompt += f"**{key}**:\n{preview}\n\n"
            else:
                prompt += f"**{key}**: {value}\n\n"

        # Requested changes
        prompt += "## REQUESTED CHANGES\n\n"
        for key, feedback in refinement_requests.items():
            prompt += f"**{key}**:\n{feedback}\n\n"

        # Instructions
        prompt += "## INSTRUCTIONS\n\n"
        prompt += "For each requested change above, generate refined content that:\n"
        prompt += "1. Incorporates the specific feedback provided\n"
        prompt += "2. Maintains consistency with the overall concept\n"
        prompt += "3. Preserves any positive aspects from the current version\n"
        prompt += "4. Takes into account the full history of changes to avoid repeating past mistakes\n"

        # Add character limit instructions if provided
        if character_limits:
            limited_items = [f"{key} ({limit} characters)" for key, limit in character_limits.items()]
            if limited_items:
                prompt += "5. **CRITICAL CHARACTER LIMITS**: " + ", ".join(limited_items) + "\n"
                prompt += "   - If any content exceeds its limit, you MUST rephrase and condense it using more concise wording.\n"
                prompt += "   - DO NOT simply crop or truncate text at the character limit.\n"
                prompt += "   - Rewrite with shorter sentences, remove redundancy, and use more efficient language.\n"
                prompt += "   - ALL key details, technical specifications, and creative direction must remain in the shortened version.\n"
                prompt += "   - Think of this as a challenge to express the same information more efficiently, not to remove information.\n"

        prompt += "\n"
        return prompt
