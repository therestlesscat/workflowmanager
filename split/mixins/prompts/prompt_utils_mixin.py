"""
Prompt utility methods

Mixin for WorkflowProcessor class.
Contains methods: _construct_rerun_prompt, _format_template_with_values, _extract_template_variables
NO LOGIC CHANGES - exact copy of original code
"""

from typing import Dict, List, Optional, Any

class PromptUtilsMixin:
    """Mixin class containing prompt utility methods."""

    def _construct_rerun_prompt(self, execution: Dict, previous_results: list, feedback: Optional[str], step_id: str = None) -> str:
        """Construct a modified prompt for rerun with variation instructions."""
        # Start with the base prompt
        base_prompt = self._construct_prompt(execution, step_id=step_id)

        # Add variation instructions
        variation_instructions = "\n\n=== IMPORTANT: VARIATION REQUIRED ===\n"
        variation_instructions += "This is a regeneration request. You MUST provide completely new and different results.\n"

        if previous_results:
            variation_instructions += f"\nPreviously generated concepts to AVOID repeating:\n"
            # Show last 10 to avoid overwhelming, with title + description
            for aesthetic_obj in previous_results[-10:]:
                # Handle both full objects (dict) and legacy strings
                if isinstance(aesthetic_obj, dict):
                    title = aesthetic_obj.get('aesthetic_title', aesthetic_obj.get('title', 'Unknown'))
                    description = aesthetic_obj.get('aesthetic_description', aesthetic_obj.get('description', ''))
                    if description:
                        variation_instructions += f"  - {title}: {description}\n"
                    else:
                        variation_instructions += f"  - {title}\n"
                else:
                    # Legacy string format
                    variation_instructions += f"  - {aesthetic_obj}\n"
            variation_instructions += "\nGenerate completely fresh concepts with different themes, moods, and visual styles.\n"

        if feedback:
            variation_instructions += f"\n=== USER FEEDBACK ===\n{feedback}\n"
            variation_instructions += "Take this feedback into account while maintaining complete originality.\n"

        variation_instructions += "\nFocus on exploring new creative directions that haven't been covered yet.\n"

        return base_prompt + variation_instructions


    def _format_template_with_values(self, template: str, values: dict) -> str:
        """Format a template string by replacing placeholders with values."""
        result = template

        # Replace each placeholder with its value
        for key, value in values.items():
            placeholder = '{' + key + '}'

            # Convert value to string
            if isinstance(value, list):
                # For lists, join with commas
                value_str = ', '.join(str(v) for v in value)
            elif isinstance(value, dict):
                # For dicts, use JSON representation
                value_str = json.dumps(value)
            else:
                value_str = str(value)

            # Replace all occurrences
            result = result.replace(placeholder, value_str)

        return result


    def _extract_template_variables(self, template_str: str) -> list:
        """Extract all variables from a template string."""
        import re
        return re.findall(r'\{([^}]+)\}', template_str)


