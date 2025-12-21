"""
Workflow File Writer - Writes workflow files from server to local filesystem

This class is used in TUI debug mode to write workflow files (stored in MongoDB)
to the local ws/ folder for debugging and inspection.
"""

import os
import json
import logging
from typing import Dict, List, Any, Optional

import requests

_logger = logging.getLogger(__name__)


class WorkflowFileWriter:
    """
    Writes workflow_files collection data to local filesystem for debugging.

    When enabled, fetches workflow files from the server API and writes them
    to the local ws/ folder, maintaining the same directory structure.
    """

    def __init__(
        self,
        project_folder: str,
        server_url: str,
        enabled: bool = False,
        session: Optional[requests.Session] = None
    ):
        """
        Initialize the workflow file writer.

        Args:
            project_folder: Path to the project folder
            server_url: Base URL of the workflow server
            enabled: Whether debug mode is enabled
            session: Optional requests session to reuse connections
        """
        self.project_folder = project_folder
        self.ws_folder = os.path.join(project_folder, 'ws')
        self.server_url = server_url.rstrip('/')
        self.enabled = enabled
        self.session = session or requests.Session()

    def sync_files(self, workflow_run_id: str) -> int:
        """
        Sync all workflow files from server to local filesystem.

        Args:
            workflow_run_id: The workflow run ID to sync files for

        Returns:
            Number of files written
        """
        if not self.enabled:
            return 0

        try:
            # Fetch files from server
            response = self.session.get(
                f"{self.server_url}/workflow/{workflow_run_id}/files",
                timeout=30
            )

            if response.status_code != 200:
                _logger.warning(f"Failed to fetch workflow files: {response.status_code}")
                return 0

            files = response.json().get('files', [])
            _logger.debug(f"Fetched {len(files)} files from server")

            # Write each file
            count = 0
            for file_doc in files:
                if self.write_file(file_doc):
                    count += 1

            return count

        except Exception as e:
            _logger.warning(f"Error syncing workflow files: {e}")
            return 0

    def sync_api_call(self, workflow_run_id: str, group_id: str) -> int:
        """
        Sync files for a specific API call from server to local filesystem.

        Args:
            workflow_run_id: The workflow run ID
            group_id: The API call group ID

        Returns:
            Number of files written
        """
        if not self.enabled:
            return 0

        try:
            # Fetch files for this API call
            response = self.session.get(
                f"{self.server_url}/workflow/{workflow_run_id}/api-calls/{group_id}",
                timeout=30
            )

            if response.status_code != 200:
                _logger.warning(f"Failed to fetch API call files: {response.status_code}")
                return 0

            result = response.json()
            files = result.get('files', [])

            # Write each file
            count = 0
            for file_doc in files:
                if self.write_file(file_doc):
                    count += 1

            return count

        except Exception as e:
            _logger.warning(f"Error syncing API call files: {e}")
            return 0

    def write_file(self, file_doc: Dict[str, Any]) -> bool:
        """
        Write a single file document to the local filesystem.

        Args:
            file_doc: File document from workflow_files collection

        Returns:
            True if file was written successfully
        """
        if not self.enabled:
            return False

        try:
            # Extract file info
            category = file_doc.get('category', 'root')
            group_id = file_doc.get('group_id')
            filename = file_doc.get('filename')
            content = file_doc.get('content')
            content_type = file_doc.get('content_type', 'text')

            if not filename:
                _logger.warning("File document missing filename")
                return False

            # Reconstruct path
            if category == 'root':
                path = os.path.join(self.ws_folder, filename)
            elif group_id:
                path = os.path.join(self.ws_folder, category, group_id, filename)
            else:
                path = os.path.join(self.ws_folder, category, filename)

            # Create directory
            os.makedirs(os.path.dirname(path), exist_ok=True)

            # Write content
            with open(path, 'w', encoding='utf-8') as f:
                if content_type == 'json':
                    json.dump(content, f, indent=2, ensure_ascii=False)
                else:
                    f.write(content if isinstance(content, str) else str(content))

            _logger.debug(f"Wrote file: {path}")
            return True

        except Exception as e:
            _logger.warning(f"Error writing file: {e}")
            return False

    def write_files(self, files: List[Dict[str, Any]]) -> int:
        """
        Write multiple file documents to local filesystem.

        Args:
            files: List of file documents

        Returns:
            Number of files written successfully
        """
        if not self.enabled:
            return 0

        count = 0
        for file_doc in files:
            if self.write_file(file_doc):
                count += 1
        return count
