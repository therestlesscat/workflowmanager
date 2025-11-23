"""
Template Builder Module - Build prompts from templates with variable substitution
"""

from typing import Dict, Any, List
from poc.engine.module_interface import Module, ModuleInput, ModuleOutput, ModuleExecutionError


class TemplateModule(Module):
    """
    Module for building prompts from templates with variable substitution.

    Inputs:
        - template: Template string with {variable} placeholders
        - variables: Dictionary of {variable_name: value} to substitute

    Outputs:
        - text: Rendered template with variables substituted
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
                description="Template string with {variable} placeholders"
            ),
            ModuleInput(
                name="variables",
                type="object",
                required=False,
                default={},
                description="Dictionary of variable names to values"
            )
        ]

    @property
    def outputs(self) -> List[ModuleOutput]:
        return [
            ModuleOutput(
                name="text",
                type="string",
                description="Rendered template with variables substituted"
            )
        ]

    def execute(self, inputs: Dict[str, Any], context) -> Dict[str, Any]:
        """Execute template rendering"""
        try:
            template = inputs['template']
            variables = self.get_input_value(inputs, 'variables')

            # Simple string formatting
            # Use .format(**variables) for {key} style placeholders
            try:
                rendered = template.format(**variables)
            except KeyError as e:
                raise ModuleExecutionError(
                    self.module_id,
                    f"Missing template variable: {str(e)}",
                    e
                )

            return {"text": rendered}

        except ModuleExecutionError:
            raise
        except Exception as e:
            raise ModuleExecutionError(
                self.module_id,
                f"Failed to render template: {str(e)}",
                e
            )
