"""
Template Module - String template with variable substitution
"""

import re
from typing import Dict, Any, List
from engine.module_interface import Module, ModuleInput, ModuleOutput, ModuleExecutionError


class TemplateModule(Module):
    """
    Module for string template rendering with variable substitution.

    Supports {{variable}} syntax for placeholders.

    Inputs:
        - template: Template string with {{variable}} placeholders
        - variables: Dictionary of variable names to values

    Outputs:
        - rendered: Rendered template string
    """

    @property
    def module_id(self) -> str:
        return "prompt.template"

    @property
    def inputs(self) -> List[ModuleInput]:
        return [
            ModuleInput(
                name="template",
                type="string",
                required=True,
                description="Template string with {{variable}} placeholders"
            ),
            ModuleInput(
                name="variables",
                type="object",
                required=True,
                description="Dictionary of variable names to values"
            ),
            ModuleInput(
                name="output_schema",
                type="object",
                required=False,
                description="JSON schema for expected output structure (optional)"
            )
        ]

    @property
    def outputs(self) -> List[ModuleOutput]:
        return [
            ModuleOutput(
                name="rendered",
                type="string",
                description="Rendered template string"
            ),
            ModuleOutput(
                name="output_schema",
                type="object",
                description="JSON schema for expected output (if provided)"
            )
        ]

    def execute(self, inputs: Dict[str, Any], context) -> Dict[str, Any]:
        """Execute template rendering"""
        try:
            template = inputs['template']
            variables = inputs['variables']
            output_schema = inputs.get('output_schema')

            # Find all {{variable}} placeholders
            pattern = r'\{\{(\w+)\}\}'
            placeholders = re.findall(pattern, template)

            # Track missing variables
            missing = []

            # Replace each placeholder
            rendered = template
            for var_name in placeholders:
                if var_name in variables:
                    # Convert value to string
                    value = str(variables[var_name])
                    rendered = rendered.replace(f"{{{{{var_name}}}}}", value)
                else:
                    missing.append(var_name)

            # Warn about missing variables
            if missing:
                context.logger.warning(
                    f"Template variables not found: {', '.join(missing)}"
                )

            context.logger.debug(f"✓ Rendered template ({len(placeholders)} variables)")
            if output_schema:
                context.logger.debug(f"✓ Output schema provided")

            # Return rendered template and schema (if provided)
            result = {"rendered": rendered}
            if output_schema:
                result["output_schema"] = output_schema

            return result

        except Exception as e:
            raise ModuleExecutionError(
                self.module_id,
                f"Failed to render template: {str(e)}",
                e
            )
