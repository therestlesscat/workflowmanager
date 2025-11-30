"""
Save JSON Module - Save data to JSON file
"""

import json
import os
from typing import Dict, Any, List
from engine.module_interface import ExecutableModule, ModuleInput, ModuleOutput, ModuleExecutionError


class SaveJSONModule(ExecutableModule):
    """
    Module for saving data to JSON file.

    Matches original script: saves with indent=2, ensure_ascii=False
    Automatically saves to ws_folder for relative paths

    Inputs:
        - data: Data to save (can be JSON string or object)
        - file_path: Path to save file (relative to ws_folder, e.g., 'scene_summary.json')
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
                description="Data to save (can be JSON string or object)"
            ),
            ModuleInput(
                name="file_path",
                type="string",
                required=True,
                description="Path to save file (relative to ws_folder)"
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

            # Parse data if it's a JSON string
            if isinstance(data, str):
                try:
                    data = json.loads(data)
                except json.JSONDecodeError as e:
                    raise ModuleExecutionError(
                        self.module_id,
                        f"Data is a string but not valid JSON: {str(e)}",
                        e
                    )

            # If file_path is relative, prepend ws_folder
            if not os.path.isabs(file_path):
                ws_folder = context.services.get('ws_folder')
                if not ws_folder:
                    # Fallback to project_folder/ws if ws_folder not provided
                    project_folder = context.services.get('project_folder', '.')
                    ws_folder = os.path.join(project_folder, 'ws')
                file_path = os.path.join(ws_folder, file_path)

            # Create directory if needed
            directory = os.path.dirname(file_path)
            if directory:
                os.makedirs(directory, exist_ok=True)

            # Save JSON (matches original script format)
            with open(file_path, 'w', encoding='utf-8') as f:
                json.dump(data, f, indent=indent, ensure_ascii=ensure_ascii)

            context.logger.info(f"Saved JSON to: {file_path}")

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
