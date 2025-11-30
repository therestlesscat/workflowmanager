"""
Loop Module - Iterate over an array

Note: This is a metadata module that provides loop information.
The actual iteration is handled by the workflow manager.
"""

from typing import Dict, Any, List
from engine.module_interface import ExecutableModule, ModuleInput, ModuleOutput, ModuleExecutionError


class LoopModule(ExecutableModule):
    """
    Module for loop iteration metadata.

    This module provides information about the loop but doesn't
    execute the loop itself - that's handled by the workflow manager.

    Inputs:
        - array: Array to iterate over
        - item_var_name: Variable name for current item (default: "item")
        - index_var_name: Variable name for current index (default: "index")

    Outputs:
        - count: Total number of items
        - array: The array being looped over (passed through)
    """

    @property
    def module_id(self) -> str:
        return "workflow.loop"

    @property
    def inputs(self) -> List[ModuleInput]:
        return [
            ModuleInput(
                name="array",
                type="array",
                required=True,
                description="Array to iterate over"
            ),
            ModuleInput(
                name="item_var_name",
                type="string",
                required=False,
                default="item",
                description="Variable name for current item"
            ),
            ModuleInput(
                name="index_var_name",
                type="string",
                required=False,
                default="index",
                description="Variable name for current index"
            )
        ]

    @property
    def outputs(self) -> List[ModuleOutput]:
        return [
            ModuleOutput(
                name="count",
                type="number",
                description="Total number of items to loop over"
            ),
            ModuleOutput(
                name="array",
                type="array",
                description="The array being looped over"
            )
        ]

    def execute(self, inputs: Dict[str, Any], context) -> Dict[str, Any]:
        """Setup loop metadata"""
        try:
            array = inputs['array']
            item_var_name = self.get_input_value(inputs, 'item_var_name')
            index_var_name = self.get_input_value(inputs, 'index_var_name')

            if not isinstance(array, list):
                raise ModuleExecutionError(
                    self.module_id,
                    f"Loop input must be an array, got {type(array).__name__}",
                    None
                )

            context.logger.debug(
                f"✓ Loop setup: {len(array)} items "
                f"(item={item_var_name}, index={index_var_name})"
            )

            return {
                "count": len(array),
                "array": array
            }

        except ModuleExecutionError:
            raise
        except Exception as e:
            raise ModuleExecutionError(
                self.module_id,
                f"Failed to setup loop: {str(e)}",
                e
            )
