"""
Extract Keys Module - Extract specific keys from an object
"""

from typing import Dict, Any, List
from engine.module_interface import ExecutableModule, ModuleInput, ModuleOutput, ModuleExecutionError


class ExtractKeysModule(ExecutableModule):
    """
    Module for extracting specific keys from an object.

    Inputs:
        - source: Source object to extract from
        - keys: List of key names to extract
        - allow_missing: Whether to allow missing keys (default: True)

    Outputs:
        - result: New object with only extracted keys
        - missing_keys: List of keys that were not found
    """

    @property
    def module_id(self) -> str:
        return "transform.extract_keys"

    @property
    def inputs(self) -> List[ModuleInput]:
        return [
            ModuleInput(
                name="source",
                type="object",
                required=True,
                description="Source object to extract from"
            ),
            ModuleInput(
                name="keys",
                type="array",
                required=True,
                description="List of key names to extract"
            ),
            ModuleInput(
                name="allow_missing",
                type="boolean",
                required=False,
                default=True,
                description="Whether to allow missing keys"
            )
        ]

    @property
    def outputs(self) -> List[ModuleOutput]:
        return [
            ModuleOutput(
                name="result",
                type="object",
                description="New object with only extracted keys"
            ),
            ModuleOutput(
                name="missing_keys",
                type="array",
                description="List of keys that were not found"
            )
        ]

    def execute(self, inputs: Dict[str, Any], context) -> Dict[str, Any]:
        """Execute key extraction"""
        try:
            source = inputs['source']
            keys = inputs['keys']
            allow_missing = self.get_input_value(inputs, 'allow_missing')

            result = {}
            missing = []

            for key in keys:
                if key in source:
                    result[key] = source[key]
                else:
                    missing.append(key)

            # Error if keys are missing and not allowed
            if missing and not allow_missing:
                raise ModuleExecutionError(
                    self.module_id,
                    f"Required keys not found: {', '.join(missing)}",
                    None
                )

            if missing:
                context.logger.debug(f"Missing keys: {', '.join(missing)}")

            context.logger.debug(f"✓ Extracted {len(result)} keys from object")

            return {
                "result": result,
                "missing_keys": missing
            }

        except ModuleExecutionError:
            raise
        except Exception as e:
            raise ModuleExecutionError(
                self.module_id,
                f"Failed to extract keys: {str(e)}",
                e
            )
