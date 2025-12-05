"""
String to Number Transform Module - Convert string to integer or float
"""

from typing import Dict, Any, List
from engine.module_interface import ExecutableModule, ModuleInput, ModuleOutput, ModuleExecutionError


class StringToNumberModule(ExecutableModule):
    """
    Module for converting a string to a number (integer or float).

    Inputs:
        - value: String value to convert
        - type: Number type - "int" or "float" (default: "int")

    Outputs:
        - number: Converted number value
    """

    @property
    def module_id(self) -> str:
        return "transform.string_to_number"

    @property
    def inputs(self) -> List[ModuleInput]:
        return [
            ModuleInput(
                name="value",
                type="string",
                required=True,
                description="String value to convert to number"
            ),
            ModuleInput(
                name="type",
                type="string",
                required=False,
                default="int",
                description="Number type: 'int' or 'float'"
            )
        ]

    @property
    def outputs(self) -> List[ModuleOutput]:
        return [
            ModuleOutput(
                name="number",
                type="number",
                description="Converted number value"
            )
        ]

    def execute(self, inputs: Dict[str, Any], context) -> Dict[str, Any]:
        """Execute string to number conversion"""
        try:
            value = inputs['value']
            number_type = self.get_input_value(inputs, 'type')

            # Handle empty or None values
            if value is None or value == '':
                raise ModuleExecutionError(
                    self.module_id,
                    "Cannot convert empty or null value to number",
                    None
                )

            # Convert to number based on type
            if number_type == 'int':
                try:
                    number = int(value)
                except ValueError as e:
                    raise ModuleExecutionError(
                        self.module_id,
                        f"Cannot convert '{value}' to integer",
                        e
                    )
            elif number_type == 'float':
                try:
                    number = float(value)
                except ValueError as e:
                    raise ModuleExecutionError(
                        self.module_id,
                        f"Cannot convert '{value}' to float",
                        e
                    )
            else:
                raise ModuleExecutionError(
                    self.module_id,
                    f"Invalid number type: {number_type}. Must be 'int' or 'float'",
                    None
                )

            return {"number": number}

        except ModuleExecutionError:
            raise
        except Exception as e:
            raise ModuleExecutionError(
                self.module_id,
                f"Failed to convert string to number: {str(e)}",
                e
            )
