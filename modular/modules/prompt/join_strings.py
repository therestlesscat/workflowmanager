"""
Join Strings Module - Join array of strings with separator
"""

from typing import Dict, Any, List
from engine.module_interface import ExecutableModule, ModuleInput, ModuleOutput, ModuleExecutionError


class JoinStringsModule(ExecutableModule):
    """
    Module for joining an array of strings with a separator.

    Inputs:
        - strings: Array of strings to join
        - separator: Separator to use (default: ", ")
        - prefix: Optional prefix to add before result (default: "")
        - suffix: Optional suffix to add after result (default: "")

    Outputs:
        - joined: Joined string
        - count: Number of strings joined
    """

    @property
    def module_id(self) -> str:
        return "prompt.join_strings"

    @property
    def inputs(self) -> List[ModuleInput]:
        return [
            ModuleInput(
                name="strings",
                type="array",
                required=True,
                description="Array of strings to join"
            ),
            ModuleInput(
                name="separator",
                type="string",
                required=False,
                default=", ",
                description="Separator to use between strings"
            ),
            ModuleInput(
                name="prefix",
                type="string",
                required=False,
                default="",
                description="Prefix to add before result"
            ),
            ModuleInput(
                name="suffix",
                type="string",
                required=False,
                default="",
                description="Suffix to add after result"
            )
        ]

    @property
    def outputs(self) -> List[ModuleOutput]:
        return [
            ModuleOutput(
                name="joined",
                type="string",
                description="Joined string"
            ),
            ModuleOutput(
                name="count",
                type="number",
                description="Number of strings joined"
            )
        ]

    def execute(self, inputs: Dict[str, Any], context) -> Dict[str, Any]:
        """Execute string joining"""
        try:
            strings = inputs['strings']
            separator = self.get_input_value(inputs, 'separator')
            prefix = self.get_input_value(inputs, 'prefix')
            suffix = self.get_input_value(inputs, 'suffix')

            # Convert all items to strings
            string_list = [str(s) for s in strings]

            # Join with separator
            joined = separator.join(string_list)

            # Add prefix and suffix
            result = prefix + joined + suffix

            context.logger.debug(f"✓ Joined {len(string_list)} strings")

            return {
                "joined": result,
                "count": len(string_list)
            }

        except Exception as e:
            raise ModuleExecutionError(
                self.module_id,
                f"Failed to join strings: {str(e)}",
                e
            )
