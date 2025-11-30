"""
Get Array Item Module - Get an item from an array by index
"""

from typing import Dict, Any, List
from engine.module_interface import ExecutableModule, ModuleInput, ModuleOutput, ModuleExecutionError


class GetArrayItemModule(ExecutableModule):
    """
    Module for getting an item from an array by index (0-based or 1-based).

    Inputs:
        - array: Source array
        - index: Index of item to get (0-based by default)
        - one_based: Whether index is 1-based (default: False)

    Outputs:
        - item: The selected array item
    """

    @property
    def module_id(self) -> str:
        return "transform.get_array_item"

    @property
    def inputs(self) -> List[ModuleInput]:
        return [
            ModuleInput(
                name="array",
                type="array",
                required=True,
                description="Source array"
            ),
            ModuleInput(
                name="index",
                type="integer",
                required=True,
                description="Index of item to get"
            ),
            ModuleInput(
                name="one_based",
                type="boolean",
                required=False,
                default=False,
                description="Whether index is 1-based (default: False for 0-based)"
            )
        ]

    @property
    def outputs(self) -> List[ModuleOutput]:
        return [
            ModuleOutput(
                name="item",
                type="any",
                description="The selected array item"
            )
        ]

    def execute(self, inputs: Dict[str, Any], context) -> Dict[str, Any]:
        """Execute array item retrieval"""
        try:
            array = inputs['array']
            index = inputs['index']
            one_based = self.get_input_value(inputs, 'one_based')

            # Validate array
            if not isinstance(array, list):
                raise ModuleExecutionError(
                    self.module_id,
                    f"Expected array, got {type(array).__name__}",
                    None
                )

            # Convert to 0-based if needed
            if one_based:
                index = index - 1

            # Validate index
            if index < 0 or index >= len(array):
                raise ModuleExecutionError(
                    self.module_id,
                    f"Index {index} out of bounds for array of length {len(array)}",
                    None
                )

            item = array[index]
            context.logger.debug(f"✓ Retrieved array item at index {index}")

            return {
                "item": item
            }

        except ModuleExecutionError:
            raise
        except Exception as e:
            raise ModuleExecutionError(
                self.module_id,
                f"Failed to get array item: {str(e)}",
                e
            )
