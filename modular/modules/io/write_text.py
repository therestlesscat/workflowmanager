"""
Write Text Module - Write text content to a file
"""

from typing import Dict, Any, List
import os
from engine.module_interface import ExecutableModule, ModuleInput, ModuleOutput, ModuleExecutionError


class WriteTextModule(ExecutableModule):
    """
    Module for writing text content to a file.

    Inputs:
        - content: Text content to write
        - file_path: Path to output file (relative to ws_folder or absolute)
        - encoding: File encoding (default: utf-8)
        - append: Whether to append to existing file (default: False)

    Outputs:
        - file_path: Absolute path to written file
        - bytes_written: Number of bytes written
    """

    @property
    def module_id(self) -> str:
        return "io.write_text"

    @property
    def inputs(self) -> List[ModuleInput]:
        return [
            ModuleInput(
                name="content",
                type="string",
                required=True,
                description="Text content to write to file"
            ),
            ModuleInput(
                name="file_path",
                type="string",
                required=True,
                description="Path to output file (relative to ws_folder or absolute)"
            ),
            ModuleInput(
                name="encoding",
                type="string",
                required=False,
                default="utf-8",
                description="File encoding (default: utf-8)"
            ),
            ModuleInput(
                name="append",
                type="boolean",
                required=False,
                default=False,
                description="Whether to append to existing file (default: False)"
            ),
            ModuleInput(
                name="save_to_project_root",
                type="boolean",
                required=False,
                default=False,
                description="Save to project root instead of ws subfolder (default: False)"
            )
        ]

    @property
    def outputs(self) -> List[ModuleOutput]:
        return [
            ModuleOutput(
                name="file_path",
                type="string",
                description="Absolute path to written file"
            ),
            ModuleOutput(
                name="bytes_written",
                type="number",
                description="Number of bytes written"
            )
        ]

    def execute(self, inputs: Dict[str, Any], context) -> Dict[str, Any]:
        """Execute text file writing"""
        try:
            content = inputs['content']
            file_path = inputs['file_path']
            encoding = self.get_input_value(inputs, 'encoding')
            append = self.get_input_value(inputs, 'append')
            save_to_project_root = self.get_input_value(inputs, 'save_to_project_root')

            # If file_path is relative, prepend appropriate folder
            if not os.path.isabs(file_path):
                if save_to_project_root:
                    # Save to project root folder
                    project_folder = context.services.get('project_folder', '.')
                    file_path = os.path.join(project_folder, file_path)
                else:
                    # Save to ws subfolder (default behavior)
                    ws_folder = context.services.get('ws_folder')
                    if not ws_folder:
                        # Fallback to project_folder/ws if ws_folder not provided
                        project_folder = context.services.get('project_folder', '.')
                        ws_folder = os.path.join(project_folder, 'ws')
                    file_path = os.path.join(ws_folder, file_path)

            # Ensure directory exists
            directory = os.path.dirname(file_path)
            if directory and not os.path.exists(directory):
                os.makedirs(directory, exist_ok=True)

            # Write file
            mode = 'a' if append else 'w'
            with open(file_path, mode, encoding=encoding) as f:
                bytes_written = f.write(content)

            context.logger.info(f"Wrote text to: {file_path}")
            context.logger.debug(f"Bytes written: {bytes_written}")

            return {
                "file_path": file_path,
                "bytes_written": bytes_written
            }

        except Exception as e:
            raise ModuleExecutionError(
                self.module_id,
                f"Failed to write text file: {str(e)}",
                e
            )
