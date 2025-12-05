"""
Conditional Module - Execute different modules based on condition
"""

from typing import Dict, Any, List
from engine.module_interface import ExecutableModule, ModuleInput, ModuleOutput, ModuleExecutionError


class ConditionalModule(ExecutableModule):
    """
    Module for conditional execution (if/else logic).

    This is a special module that doesn't execute directly but provides
    conditional logic information for the workflow manager.

    Inputs:
        - condition_value: Value to evaluate
        - operator: Comparison operator (equals, not_equals, exists, is_true, is_false)
        - compare_value: Value to compare against (optional for exists/is_true/is_false)

    Outputs:
        - result: Boolean result of condition evaluation
        - matched: Which branch matched ("if" or "else")
    """

    @property
    def module_id(self) -> str:
        return "workflow.conditional"

    @property
    def inputs(self) -> List[ModuleInput]:
        return [
            ModuleInput(
                name="condition_value",
                type="string",
                required=True,
                description="Value to evaluate"
            ),
            ModuleInput(
                name="operator",
                type="string",
                required=False,
                default="is_true",
                description="Comparison operator (equals, not_equals, exists, is_true, is_false)"
            ),
            ModuleInput(
                name="compare_value",
                type="string",
                required=False,
                default=None,
                description="Value to compare against (optional)"
            )
        ]

    @property
    def outputs(self) -> List[ModuleOutput]:
        return [
            ModuleOutput(
                name="result",
                type="boolean",
                description="Boolean result of condition evaluation"
            ),
            ModuleOutput(
                name="matched",
                type="string",
                description="Which branch matched (\"if\" or \"else\")"
            )
        ]

    def execute(self, inputs: Dict[str, Any], context) -> Dict[str, Any]:
        """Execute condition evaluation"""
        try:
            condition_value = inputs['condition_value']
            operator = self.get_input_value(inputs, 'operator')
            compare_value = self.get_input_value(inputs, 'compare_value')

            result = False

            if operator == "equals":
                result = str(condition_value) == str(compare_value)
            elif operator == "not_equals":
                result = str(condition_value) != str(compare_value)
            elif operator == "exists":
                result = condition_value is not None and condition_value != ""
            elif operator == "is_true":
                result = self._is_truthy(condition_value)
            elif operator == "is_false":
                result = not self._is_truthy(condition_value)
            else:
                context.logger.warning(f"Unknown operator: {operator}, using is_true")
                result = self._is_truthy(condition_value)

            matched = "if" if result else "else"

            context.logger.debug(f"✓ Condition evaluated: {result} (matched: {matched})")

            return {
                "result": result,
                "matched": matched
            }

        except Exception as e:
            raise ModuleExecutionError(
                self.module_id,
                f"Failed to evaluate condition: {str(e)}",
                e
            )

    def _is_truthy(self, value: Any) -> bool:
        """Check if value is truthy"""
        if value is None:
            return False
        if isinstance(value, bool):
            return value
        if isinstance(value, str):
            return value.lower() not in ["false", "0", "", "no", "none"]
        if isinstance(value, (int, float)):
            return value != 0
        return bool(value)
