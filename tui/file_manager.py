"""
TUI File Manager

Syncs workflow files from the server's workflow_files collection
to the local project folder (ws/ subfolder) in the background.

Monitors workflow_state from the files API to know when to stop polling.
"""

import json
import logging
import os
import threading
from typing import Dict, Any, Optional, Set

_logger = logging.getLogger(__name__)

# Custom TRACE level for very verbose logging (below DEBUG)
TRACE = 5


class FileManager:
    """
    Syncs workflow files from server to local project folder.

    Monitors workflow_state from the files API response to automatically
    stop polling when the workflow completes and all files are synced.

    Usage:
        file_manager = FileManager(server_url, workflow_run_id, project_folder)
        file_manager.start()  # Start background sync

        # Wait for sync to complete (workflow done + no more files)
        file_manager.wait_for_completion(timeout=10.0)

        file_manager.stop()  # Stop when done
    """

    def __init__(
        self,
        server_url: str,
        workflow_run_id: str,
        project_folder: str,
        poll_interval: float = 2.0
    ):
        """
        Initialize the file manager.

        Args:
            server_url: Base URL of the workflow server
            workflow_run_id: ID of the workflow to track
            project_folder: Local project folder to save files to
            poll_interval: How often to check for new files (seconds)
        """
        self.server_url = server_url.rstrip('/')
        self.workflow_run_id = workflow_run_id
        self.project_folder = project_folder
        self.poll_interval = poll_interval

        # Track which files we've already synced
        self._synced_files: Set[str] = set()
        self._sync_lock = threading.Lock()

        # Track last sync time for incremental fetching
        self._last_sync_time: Optional[str] = None

        # Workflow state from API
        self._workflow_state: Optional[Dict[str, Any]] = None
        self._sync_complete = threading.Event()

        # Connection management
        self._running = False
        self._thread: Optional[threading.Thread] = None
        self._stop_event = threading.Event()

        # Stats
        self._files_synced = 0
        self._last_error: Optional[str] = None

        # Create ws folder
        self.ws_folder = os.path.join(project_folder, 'ws')
        os.makedirs(self.ws_folder, exist_ok=True)

    def start(self) -> bool:
        """
        Start the file synchronization in background thread.

        Returns True if started successfully, False if already running.
        """
        if self._running:
            return False

        self._running = True
        self._stop_event.clear()
        self._sync_complete.clear()
        self._thread = threading.Thread(target=self._run_sync, daemon=True)
        self._thread.start()

        _logger.log(TRACE, f"[FileManager] Started background file sync to {self.ws_folder}")
        return True

    def stop(self):
        """Stop the file synchronization."""
        self._stop_event.set()
        self._running = False

        if self._thread and self._thread.is_alive():
            self._thread.join(timeout=2.0)

        _logger.log(TRACE, f"[FileManager] Stopped (synced {self._files_synced} files)")

    def final_sync(self):
        """
        Do a final sync to ensure all files are downloaded.

        Call this before stop() when workflow completes to ensure
        no files are missed due to polling timing.
        """
        try:
            _logger.log(TRACE, "[FileManager] Running final sync...")
            self._sync_files()
            _logger.log(TRACE, f"[FileManager] Final sync complete (total: {self._files_synced} files)")
        except Exception as e:
            _logger.log(TRACE, f"[FileManager] Final sync error: {e}")

    def wait_for_completion(self, timeout: float = 10.0) -> bool:
        """
        Wait for sync to complete (workflow done + all files synced).

        Args:
            timeout: Maximum time to wait in seconds

        Returns:
            True if sync completed, False if timeout
        """
        return self._sync_complete.wait(timeout=timeout)

    def is_sync_complete(self) -> bool:
        """Check if sync is complete."""
        return self._sync_complete.is_set()

    def get_workflow_state(self) -> Optional[Dict[str, Any]]:
        """Get the last known workflow state."""
        return self._workflow_state

    def get_stats(self) -> Dict[str, Any]:
        """Get sync statistics."""
        with self._sync_lock:
            return {
                "files_synced": self._files_synced,
                "tracked_files": len(self._synced_files),
                "last_error": self._last_error,
                "sync_complete": self._sync_complete.is_set(),
                "workflow_state": self._workflow_state
            }

    def _run_sync(self):
        """Background thread that polls for new files."""
        import requests

        # Suppress urllib3 debug logs for file sync requests
        logging.getLogger("urllib3").setLevel(logging.WARNING)

        _logger.log(TRACE, f"[FileManager] Starting sync for workflow {self.workflow_run_id[:8]}...")

        while not self._stop_event.is_set():
            try:
                had_new_files = self._sync_files()

                # Check if we should stop
                if self._should_stop_polling(had_new_files):
                    _logger.log(TRACE, "[FileManager] Sync complete - workflow done and no more files")
                    self._sync_complete.set()
                    break

            except Exception as e:
                self._last_error = str(e)
                _logger.log(TRACE, f"[FileManager] Error in sync: {e}")

            # Wait before next poll
            self._stop_event.wait(timeout=self.poll_interval)

        _logger.log(TRACE, f"[FileManager] Sync stopped for workflow {self.workflow_run_id[:8]}...")

    def _should_stop_polling(self, had_new_files: bool) -> bool:
        """
        Determine if we should stop polling.

        Stop when:
        1. Workflow status is "completed" or "error"
        2. No new files in this poll cycle
        """
        if not self._workflow_state:
            return False

        status = self._workflow_state.get("status", "running")

        if status in ("completed", "error"):
            # Workflow is done - if no new files, we're caught up
            if not had_new_files:
                return True

        return False

    def _sync_files(self) -> bool:
        """
        Fetch new files from server and save to local folder.

        Returns:
            True if new files were synced, False otherwise
        """
        import requests

        url = f"{self.server_url}/workflow/{self.workflow_run_id}/files"

        # Use since parameter for incremental sync
        params = {}
        if self._last_sync_time:
            params['since'] = self._last_sync_time

        try:
            response = requests.get(url, params=params, timeout=10)

            if response.status_code != 200:
                self._last_error = f"HTTP {response.status_code}"
                return False

            data = response.json()
            files = data.get("files", [])

            # Update workflow state
            self._workflow_state = data.get("workflow_state")

            if not files:
                return False

            # Track the latest created_at for next incremental fetch
            latest_time = None
            new_files_count = 0

            for file_doc in files:
                file_id = file_doc.get("file_id")

                # Skip already synced files (safety check)
                with self._sync_lock:
                    if file_id in self._synced_files:
                        continue

                # Save file to local folder
                self._save_file(file_doc)

                # Mark as synced
                with self._sync_lock:
                    self._synced_files.add(file_id)
                    self._files_synced += 1
                    new_files_count += 1

                # Track latest created_at
                created_at = file_doc.get("created_at")
                if created_at and (not latest_time or created_at > latest_time):
                    latest_time = created_at

            # Update last sync time for next incremental fetch
            if latest_time:
                self._last_sync_time = latest_time

            if new_files_count > 0:
                _logger.log(TRACE, f"[FileManager] Synced {new_files_count} new files")

            return new_files_count > 0

        except requests.exceptions.Timeout:
            _logger.log(TRACE, "[FileManager] Request timeout")
            return False
        except requests.exceptions.ConnectionError as e:
            _logger.log(TRACE, f"[FileManager] Connection error: {e}")
            self._last_error = str(e)
            return False

    def _save_file(self, file_doc: Dict[str, Any]):
        """Save a file document to the local filesystem (ws/ subfolder)."""
        category = file_doc.get("category", "outputs")
        group_id = file_doc.get("group_id")
        filename = file_doc.get("filename")
        content = file_doc.get("content")
        content_type = file_doc.get("content_type", "text")

        if not filename or content is None:
            return

        # Build path: ws/{category}/{group_id}/{filename}
        if group_id:
            file_dir = os.path.join(self.ws_folder, category, group_id)
        else:
            file_dir = os.path.join(self.ws_folder, category)
        file_path = os.path.join(file_dir, filename)

        os.makedirs(file_dir, exist_ok=True)

        # Write content
        try:
            # Determine if this is JSON content
            is_json = content_type == "json" or filename.endswith(".json")

            if is_json:
                # If content is a string, parse it first
                if isinstance(content, str):
                    try:
                        content = json.loads(content)
                    except json.JSONDecodeError:
                        pass  # Not valid JSON, write as-is

                # Write with indentation if it's a dict/list
                if isinstance(content, (dict, list)):
                    with open(file_path, 'w', encoding='utf-8') as f:
                        json.dump(content, f, indent=2, ensure_ascii=False)
                else:
                    with open(file_path, 'w', encoding='utf-8') as f:
                        f.write(str(content))
            else:
                with open(file_path, 'w', encoding='utf-8') as f:
                    f.write(str(content))

            _logger.log(TRACE, f"[FileManager] Saved: {file_path}")

        except Exception as e:
            _logger.log(TRACE, f"[FileManager] Error saving {file_path}: {e}")
            self._last_error = str(e)


# Global file manager instance (set by workflow runner)
_global_file_manager: Optional[FileManager] = None


def get_file_manager() -> Optional[FileManager]:
    """Get the global file manager instance."""
    return _global_file_manager


def set_file_manager(manager: Optional[FileManager]):
    """Set the global file manager instance."""
    global _global_file_manager
    _global_file_manager = manager
