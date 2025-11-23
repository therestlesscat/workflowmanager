"""
Print Separator Module - Display separator lines
"""

from typing import Dict, Any, List
from engine.module_interface import Module, ModuleInput, ModuleOutput, ModuleExecutionError


class PrintSeparatorModule(Module):
    """
    Module for displaying separator lines.

    Matches original script formatting:
    ────────────────────────────────────────────────────────────────────────────────
    or
    ================================================================================

    Inputs:
        - character: Character to use for separator ('─', '=', '-', etc.)
        - width: Width of separator line
        - newline_before: Add newline before separator
        - newline_after: Add newline after separator

    Outputs:
        - (none - this is a side-effect module)
    """

    @property
    def module_id(self) -> str:
        return "display.print_separator"

    @property
    def inputs(self) -> List[ModuleInput]:
        return [
            ModuleInput(
                name="character",
                type="string",
                required=False,
                default="─",
                description="Character to use for separator"
            ),
            ModuleInput(
                name="width",
                type="number",
                required=False,
                default=80,
                description="Width of separator line"
            ),
            ModuleInput(
                name="newline_before",
                type="boolean",
                required=False,
                default=False,
                description="Add newline before separator"
            ),
            ModuleInput(
                name="newline_after",
                type="boolean",
                required=False,
                default=False,
                description="Add newline after separator"
            )
        ]

    @property
    def outputs(self) -> List[ModuleOutput]:
        # This is a side-effect module with no outputs
        return []

    def execute(self, inputs: Dict[str, Any], context) -> Dict[str, Any]:
        """Execute separator printing"""
        try:
            character = self.get_input_value(inputs, 'character')
            width = int(self.get_input_value(inputs, 'width'))
            newline_before = self.get_input_value(inputs, 'newline_before')
            newline_after = self.get_input_value(inputs, 'newline_after')

            # Build separator line
            separator = character * width

            # Add newlines if requested
            if newline_before:
                context.logger.info("")

            context.logger.info(separator)

            if newline_after:
                context.logger.info("")

            # No outputs for side-effect module
            return {}

        except Exception as e:
            raise ModuleExecutionError(
                self.module_id,
                f"Failed to print separator: {str(e)}",
                e
            )
