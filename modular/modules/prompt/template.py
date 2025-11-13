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
            )
        ]

    @property
    def outputs(self) -> List[ModuleOutput]:
        return [
            ModuleOutput(
                name="rendered",
                type="string",
                description="Rendered template string"
            )
        ]

    def execute(self, inputs: Dict[str, Any], context) -> Dict[str, Any]:
        """Execute template rendering"""
        try:
            template = inputs['template']
            variables = inputs['variables']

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

            return {"rendered": rendered}

        except Exception as e:
            raise ModuleExecutionError(
                self.module_id,
                f"Failed to render template: {str(e)}",
                e
            )
