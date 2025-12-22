"""
Client Write Module - Write files to client's project folder

Stores file data in the workflow_files collection with category="client_write".
The TUI FileManager detects this category and writes to the project folder root
instead of the ws/ subfolder.
"""

import json
from typing import Dict, Any, List
from engine.module_interface import ExecutableModule, ModuleInput, ModuleOutput, ModuleExecutionError


class ClientWriteModule(ExecutableModule):
    """
    Module for writing files to the client's project folder.

    Unlike io.save_json which syncs to ws/ subfolder, this module's files
    are written directly to the project folder root by the TUI.

    Inputs:
        - content: Data to write (string or object)
        - filename: Target filename (e.g., 'workflow_summary.json')
        - format: Optional format hint - "json" or "text" (default: auto-detect)

    Outputs:
        - file_id: Database file ID
        - filename: The filename used
        - success: Boolean indicating success
    """

    @property
    def module_id(self) -> str:
        return "io.client_write"

    @property
    def inputs(self) -> List[ModuleInput]:
        return [
            ModuleInput(
                name="content",
                type="any",
                required=True,
                description="Data to write (string or object)"
            ),
            ModuleInput(
                name="filename",
                type="string",
                required=True,
                description="Target filename (e.g., 'workflow_summary.json')"
            ),
            ModuleInput(
                name="format",
                type="string",
                required=False,
                default=None,
                description="Format hint: 'json' or 'text' (default: auto-detect from filename)"
            )
        ]

    @property
    def outputs(self) -> List[ModuleOutput]:
        return [
            ModuleOutput(
                name="file_id",
                type="string",
                description="Database file ID"
            ),
            ModuleOutput(
                name="filename",
                type="string",
                description="The filename used"
            ),
            ModuleOutput(
                name="success",
                type="boolean",
                description="Whether write was successful"
            )
        ]

    def execute(self, inputs: Dict[str, Any], context) -> Dict[str, Any]:
        """Execute client file write"""
        try:
            content = inputs['content']
            filename = inputs['filename']
            format_hint = self.get_input_value(inputs, 'format')

            # Auto-detect format from filename if not specified
            if format_hint is None:
                if filename.endswith('.json'):
                    format_hint = 'json'
                else:
                    format_hint = 'text'

            # Process content based on format
            if format_hint == 'json':
                # Ensure content is JSON-serializable
                if isinstance(content, str):
                    try:
                        content = json.loads(content)
                    except json.JSONDecodeError:
                        # Not valid JSON string, wrap it
                        pass
                content_type = "json"
            else:
                # Convert to string if needed
                if not isinstance(content, str):
                    content = str(content)
                content_type = "text"

            # Store in database with special category "client_write"
            # TUI FileManager will detect this and write to project root
            file_id = context.db.store_workflow_file(
                workflow_run_id=context.workflow_run_id,
                category="client_write",
                group_id=None,
                filename=filename,
                content=content,
                content_type=content_type,
                metadata={
                    "step_id": getattr(context, 'step_id', None),
                    "format": format_hint
                },
                branch_id=getattr(context, 'branch_id', None)
            )

            context.logger.info(f"Stored client file: {filename} (file_id={file_id})")

            return {
                "file_id": file_id,
                "filename": filename,
                "success": True
            }

        except Exception as e:
            raise ModuleExecutionError(
                self.module_id,
                f"Failed to store client file: {str(e)}",
                e
            )
