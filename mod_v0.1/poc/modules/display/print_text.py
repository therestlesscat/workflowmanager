"""
Print Text Module - Display text to console
"""

from typing import Dict, Any, List
from poc.engine.module_interface import Module, ModuleInput, ModuleOutput, ModuleExecutionError


class PrintTextModule(Module):
    """
    Module for displaying text to console.

    Inputs:
        - text: Text to display
        - prefix: Optional prefix (e.g., "Result: ")
        - header: Optional header to display before text

    Outputs:
        - (none - this is a side-effect module)
    """

    @property
    def module_id(self) -> str:
        return "display.print_text"

    @property
    def inputs(self) -> List[ModuleInput]:
        return [
            ModuleInput(
                name="text",
                type="string",
                required=True,
                description="Text to display"
            ),
            ModuleInput(
                name="prefix",
                type="string",
                required=False,
                default="",
                description="Optional prefix before text"
            ),
            ModuleInput(
                name="header",
                type="string",
                required=False,
                default="",
                description="Optional header to display first"
            )
        ]

    @property
    def outputs(self) -> List[ModuleOutput]:
        # This is a side-effect module with no outputs
        return []

    def execute(self, inputs: Dict[str, Any], context) -> Dict[str, Any]:
        """Execute text printing"""
        try:
            text = inputs['text']
            prefix = self.get_input_value(inputs, 'prefix')
            header = self.get_input_value(inputs, 'header')

            # Display header if provided
            if header:
                context.logger.info("")
                context.logger.info("=" * 80)
                context.logger.info(header)
                context.logger.info("=" * 80)

            # Display text with optional prefix
            if prefix:
                context.logger.info(f"{prefix}{text}")
            else:
                context.logger.info(text)

            # No outputs for side-effect module
            return {}

        except Exception as e:
            raise ModuleExecutionError(
                self.module_id,
                f"Failed to print text: {str(e)}",
                e
            )
