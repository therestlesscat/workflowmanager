"""
FileDownloadStrategy - Handles FILE_DOWNLOAD interactions.

Writes files sent from the server to the client's project folder.
"""

import json
import os
from contracts import InteractionRequest, InteractionResponse
from .base import InteractionStrategy


class FileDownloadStrategy(InteractionStrategy):
    """Strategy for handling file download interactions."""

    def handle(self, request: InteractionRequest) -> InteractionResponse:
        """Handle file download interaction - write file to project folder."""
        try:
            filename = request.file_name
            content = request.file_content
            content_type = request.file_content_type
            destination = request.file_destination

            # Get project folder from handler
            project_folder = self.handler.project_folder
            if not project_folder:
                return InteractionResponse(
                    interaction_id=request.interaction_id,
                    file_written=False,
                    file_error="Project folder not configured"
                )

            # Determine target directory
            if destination == "ws":
                target_dir = os.path.join(project_folder, "ws")
            else:
                # "root" or default - write to project folder
                target_dir = project_folder

            # Ensure directory exists
            os.makedirs(target_dir, exist_ok=True)

            # Build full path
            file_path = os.path.join(target_dir, filename)

            # Write the file
            self._write_file(file_path, content, content_type)

            self._log(f"Saved: {filename}")

            return InteractionResponse(
                interaction_id=request.interaction_id,
                file_written=True,
                file_path=file_path
            )

        except Exception as e:
            error_msg = str(e)
            self._log_warning(f"Failed to write {request.file_name}: {error_msg}")
            return InteractionResponse(
                interaction_id=request.interaction_id,
                file_written=False,
                file_error=error_msg
            )

    def _write_file(self, file_path: str, content, content_type: str):
        """Write content to file based on content type."""
        if content_type == "json":
            # Write as formatted JSON
            if isinstance(content, str):
                try:
                    content = json.loads(content)
                except json.JSONDecodeError:
                    pass  # Keep as string

            if isinstance(content, (dict, list)):
                with open(file_path, 'w', encoding='utf-8') as f:
                    json.dump(content, f, indent=2, ensure_ascii=False)
            else:
                with open(file_path, 'w', encoding='utf-8') as f:
                    f.write(str(content))
        else:
            # Write as text
            with open(file_path, 'w', encoding='utf-8') as f:
                f.write(str(content))
