"""
Map Fields Module - Transform object fields with mapping
"""

from typing import Dict, Any, List
from engine.module_interface import ExecutableModule, ModuleInput, ModuleOutput, ModuleExecutionError


class MapFieldsModule(ExecutableModule):
    """
    Module for mapping/renaming fields in an object.

    Inputs:
        - source: Source object
        - mapping: Dictionary mapping old field names to new field names
        - keep_unmapped: Whether to keep fields not in mapping (default: False)

    Outputs:
        - result: New object with mapped field names
    """

    @property
    def module_id(self) -> str:
        return "transform.map_fields"

    @property
    def inputs(self) -> List[ModuleInput]:
        return [
            ModuleInput(
                name="source",
                type="object",
                required=True,
                description="Source object"
            ),
            ModuleInput(
                name="mapping",
                type="object",
                required=True,
                description="Dictionary mapping old field names to new field names"
            ),
            ModuleInput(
                name="keep_unmapped",
                type="boolean",
                required=False,
                default=False,
                description="Whether to keep fields not in mapping"
            )
        ]

    @property
    def outputs(self) -> List[ModuleOutput]:
        return [
            ModuleOutput(
                name="result",
                type="object",
                description="New object with mapped field names"
            )
        ]

    def execute(self, inputs: Dict[str, Any], context) -> Dict[str, Any]:
        """Execute field mapping"""
        try:
            source = inputs['source']
            mapping = inputs['mapping']
            keep_unmapped = self.get_input_value(inputs, 'keep_unmapped')

            result = {}

            # Apply mapping
            for old_key, new_key in mapping.items():
                if old_key in source:
                    result[new_key] = source[old_key]

            # Keep unmapped fields if requested
            if keep_unmapped:
                for key, value in source.items():
                    if key not in mapping and key not in result:
                        result[key] = value

            context.logger.debug(f"✓ Mapped {len(result)} fields")

            return {"result": result}

        except Exception as e:
            raise ModuleExecutionError(
                self.module_id,
                f"Failed to map fields: {str(e)}",
                e
            )
