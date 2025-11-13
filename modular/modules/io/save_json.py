"""
Save JSON Module - Save data to JSON file
"""

import json
import os
from typing import Dict, Any, List
from engine.module_interface import Module, ModuleInput, ModuleOutput, ModuleExecutionError


class SaveJSONModule(Module):
    """
    Module for saving data to JSON file.

    Matches original script: saves with indent=2, ensure_ascii=False

    Inputs:
        - data: Data to save (must be JSON-serializable)
        - file_path: Path to save file
        - indent: Number of spaces for indentation (default: 2)
        - ensure_ascii: Whether to ensure ASCII encoding (default: False)

    Outputs:
        - file_path: Path where file was saved
        - success: Boolean indicating success
    """

    @property
    def module_id(self) -> str:
        return "io.save_json"

    @property
    def inputs(self) -> List[ModuleInput]:
        return [
            ModuleInput(
                name="data",
                type="object",
                required=True,
                description="Data to save (must be JSON-serializable)"
            ),
            ModuleInput(
                name="file_path",
                type="string",
                required=True,
                description="Path to save file"
            ),
            ModuleInput(
                name="indent",
                type="number",
                required=False,
                default=2,
                description="Number of spaces for JSON indentation"
            ),
            ModuleInput(
                name="ensure_ascii",
                type="boolean",
                required=False,
                default=False,
                description="Whether to ensure ASCII encoding"
            )
        ]

    @property
    def outputs(self) -> List[ModuleOutput]:
        return [
            ModuleOutput(
                name="file_path",
                type="string",
                description="Path where file was saved"
            ),
            ModuleOutput(
                name="success",
                type="boolean",
                description="Whether save was successful"
            )
        ]

    def execute(self, inputs: Dict[str, Any], context) -> Dict[str, Any]:
        """Execute JSON save"""
        try:
            data = inputs['data']
            file_path = inputs['file_path']
            indent = self.get_input_value(inputs, 'indent')
            ensure_ascii = self.get_input_value(inputs, 'ensure_ascii')

            # Create directory if needed
            directory = os.path.dirname(file_path)
            if directory:
                os.makedirs(directory, exist_ok=True)

            # Save JSON (matches original script format)
            with open(file_path, 'w', encoding='utf-8') as f:
                json.dump(data, f, indent=indent, ensure_ascii=ensure_ascii)

            context.logger.info(f"✓ Saved JSON to: {file_path}")

            return {
                "file_path": file_path,
                "success": True
            }

        except (IOError, OSError) as e:
            raise ModuleExecutionError(
                self.module_id,
                f"Failed to save file: {str(e)}",
                e
            )
        except (TypeError, ValueError) as e:
            raise ModuleExecutionError(
                self.module_id,
                f"Data is not JSON-serializable: {str(e)}",
                e
            )
        except Exception as e:
            raise ModuleExecutionError(
                self.module_id,
                f"Unexpected error: {str(e)}",
                e
            )
