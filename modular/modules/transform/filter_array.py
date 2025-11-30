"""
Filter Array Module - Filter array based on condition
"""

from typing import Dict, Any, List
from engine.module_interface import ExecutableModule, ModuleInput, ModuleOutput, ModuleExecutionError


class FilterArrayModule(ExecutableModule):
    """
    Module for filtering array items based on a field value.

    Inputs:
        - array: Array to filter
        - field: Field name to check (optional for primitive arrays)
        - value: Value to match
        - operator: Comparison operator (equals, not_equals, contains, greater_than, less_than)

    Outputs:
        - result: Filtered array
        - count: Number of items in filtered result
    """

    @property
    def module_id(self) -> str:
        return "transform.filter_array"

    @property
    def inputs(self) -> List[ModuleInput]:
        return [
            ModuleInput(
                name="array",
                type="array",
                required=True,
                description="Array to filter"
            ),
            ModuleInput(
                name="field",
                type="string",
                required=False,
                default=None,
                description="Field name to check (optional for primitive arrays)"
            ),
            ModuleInput(
                name="value",
                type="string",
                required=True,
                description="Value to match"
            ),
            ModuleInput(
                name="operator",
                type="string",
                required=False,
                default="equals",
                description="Comparison operator (equals, not_equals, contains)"
            )
        ]

    @property
    def outputs(self) -> List[ModuleOutput]:
        return [
            ModuleOutput(
                name="result",
                type="array",
                description="Filtered array"
            ),
            ModuleOutput(
                name="count",
                type="number",
                description="Number of items in result"
            )
        ]

    def execute(self, inputs: Dict[str, Any], context) -> Dict[str, Any]:
        """Execute array filtering"""
        try:
            array = inputs['array']
            field = self.get_input_value(inputs, 'field')
            value = inputs['value']
            operator = self.get_input_value(inputs, 'operator')

            result = []

            for item in array:
                # Get item value
                if field is not None:
                    if isinstance(item, dict) and field in item:
                        item_value = item[field]
                    else:
                        continue
                else:
                    item_value = item

                # Apply operator
                match = False
                if operator == "equals":
                    match = str(item_value) == str(value)
                elif operator == "not_equals":
                    match = str(item_value) != str(value)
                elif operator == "contains":
                    match = str(value) in str(item_value)
                else:
                    context.logger.warning(f"Unknown operator: {operator}, using equals")
                    match = str(item_value) == str(value)

                if match:
                    result.append(item)

            context.logger.debug(f"✓ Filtered array: {len(array)} → {len(result)} items")

            return {
                "result": result,
                "count": len(result)
            }

        except Exception as e:
            raise ModuleExecutionError(
                self.module_id,
                f"Failed to filter array: {str(e)}",
                e
            )
