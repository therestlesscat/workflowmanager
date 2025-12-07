"""
Load JSON Module - Load data from JSON file
"""

import json
import os
from typing import Dict, Any, List
from engine.module_interface import ExecutableModule, ModuleInput, ModuleOutput, ModuleExecutionError


class LoadJSONModule(ExecutableModule):
    """
    Module for loading data from JSON file.

    Inputs:
        - file_path: Path to JSON file to load
        - default: Default value to return if file doesn't exist (optional)
        - required: Whether file must exist (default: True)

    Outputs:
        - data: Loaded JSON data
        - file_exists: Boolean indicating if file existed
    """

    @property
    def module_id(self) -> str:
        return "io.load_json"

    @property
    def inputs(self) -> List[ModuleInput]:
        return [
            ModuleInput(
                name="file_path",
                type="string",
                required=True,
                description="Path to JSON file to load"
            ),
            ModuleInput(
                name="default",
                type="object",
                required=False,
                default=None,
                description="Default value if file doesn't exist"
            ),
            ModuleInput(
                name="required",
                type="boolean",
                required=False,
                default=True,
                description="Whether file must exist"
            )
        ]

    @property
    def outputs(self) -> List[ModuleOutput]:
        return [
            ModuleOutput(
                name="data",
                type="object",
                description="Loaded JSON data"
            ),
            ModuleOutput(
                name="file_exists",
                type="boolean",
                description="Whether file existed"
            )
        ]

    def execute(self, inputs: Dict[str, Any], context) -> Dict[str, Any]:
        """Execute JSON load"""
        try:
            file_path = inputs['file_path']
            default = self.get_input_value(inputs, 'default')
            required = self.get_input_value(inputs, 'required')

            # Check if file exists
            if not os.path.exists(file_path):
                if required:
                    raise ModuleExecutionError(
                        self.module_id,
                        f"Required file not found: {file_path}",
                        None
                    )
                else:
                    context.logger.debug(f"File not found, using default: {file_path}")
                    return {
                        "data": default,
                        "file_exists": False
                    }

            # Load JSON
            with open(file_path, 'r', encoding='utf-8') as f:
                data = json.load(f)

            context.logger.debug(f"✓ Loaded JSON from: {file_path}")

            return {
                "data": data,
                "file_exists": True
            }

        except json.JSONDecodeError as e:
            raise ModuleExecutionError(
                self.module_id,
                f"Invalid JSON in file {file_path}: {str(e)}",
                e
            )
        except (IOError, OSError) as e:
            raise ModuleExecutionError(
                self.module_id,
                f"Failed to read file: {str(e)}",
                e
            )
        except Exception as e:
            raise ModuleExecutionError(
                self.module_id,
                f"Unexpected error: {str(e)}",
                e
            )
