"""
Print Section Module - Display section headers with ### prefix
"""

from typing import Dict, Any, List
from engine.module_interface import Module, ModuleInput, ModuleOutput, ModuleExecutionError


class PrintSectionModule(Module):
    """
    Module for displaying section headers.

    Matches original script formatting:
    ### Section Name

    Inputs:
        - text: Section text to display
        - separator: Optional separator line after header (e.g., "─", "=")
        - separator_width: Width of separator line if used

    Outputs:
        - (none - this is a side-effect module)
    """

    @property
    def module_id(self) -> str:
        return "display.print_section"

    @property
    def inputs(self) -> List[ModuleInput]:
        return [
            ModuleInput(
                name="text",
                type="string",
                required=True,
                description="Section text to display"
            ),
            ModuleInput(
                name="separator",
                type="string",
                required=False,
                default="",
                description="Optional separator character (e.g., '─', '=')"
            ),
            ModuleInput(
                name="separator_width",
                type="number",
                required=False,
                default=80,
                description="Width of separator line if used"
            )
        ]

    @property
    def outputs(self) -> List[ModuleOutput]:
        # This is a side-effect module with no outputs
        return []

    def execute(self, inputs: Dict[str, Any], context) -> Dict[str, Any]:
        """Execute section printing"""
        try:
            text = inputs['text']
            separator = self.get_input_value(inputs, 'separator')
            separator_width = int(self.get_input_value(inputs, 'separator_width'))

            # Display section header (matches original script style)
            context.logger.info(f"### {text}\n")

            # Display separator if specified
            if separator:
                context.logger.info(separator * separator_width)

            # No outputs for side-effect module
            return {}

        except Exception as e:
            raise ModuleExecutionError(
                self.module_id,
                f"Failed to print section: {str(e)}",
                e
            )
