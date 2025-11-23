"""
Print Header Module - Display formatted section headers matching original script style
"""

from typing import Dict, Any, List
from engine.module_interface import Module, ModuleInput, ModuleOutput, ModuleExecutionError


class PrintHeaderModule(Module):
    """
    Module for displaying section headers with proper formatting.

    Matches original script formatting:
    ================================================================================
    📝 HEADER TEXT
    ================================================================================

    Inputs:
        - text: Header text to display
        - emoji: Optional emoji prefix (e.g., "📝", "🎨", "🎵")
        - width: Width of separator line (default: 80)

    Outputs:
        - (none - this is a side-effect module)
    """

    @property
    def module_id(self) -> str:
        return "display.print_header"

    @property
    def inputs(self) -> List[ModuleInput]:
        return [
            ModuleInput(
                name="text",
                type="string",
                required=True,
                description="Header text to display"
            ),
            ModuleInput(
                name="emoji",
                type="string",
                required=False,
                default="",
                description="Optional emoji prefix"
            ),
            ModuleInput(
                name="width",
                type="number",
                required=False,
                default=80,
                description="Width of separator line"
            )
        ]

    @property
    def outputs(self) -> List[ModuleOutput]:
        # This is a side-effect module with no outputs
        return []

    def execute(self, inputs: Dict[str, Any], context) -> Dict[str, Any]:
        """Execute header printing"""
        try:
            text = inputs['text']
            emoji = self.get_input_value(inputs, 'emoji')
            width = int(self.get_input_value(inputs, 'width'))

            # Format header text with optional emoji
            if emoji:
                header_text = f"{emoji} {text}"
            else:
                header_text = text

            # Display header with separators (matches original script style)
            separator = '=' * width
            context.logger.info(f"\n{separator}")
            context.logger.info(header_text)
            context.logger.info(f"{separator}\n")

            # No outputs for side-effect module
            return {}

        except Exception as e:
            raise ModuleExecutionError(
                self.module_id,
                f"Failed to print header: {str(e)}",
                e
            )
