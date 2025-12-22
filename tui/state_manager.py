"""
TUI State Manager

Manages a local copy of workflow state synchronized with the server
via SSE state streaming. Provides state access for Jinja2 rendering.
"""

import json
import logging
import threading
from typing import Dict, Any, Optional, Callable

_logger = logging.getLogger(__name__)

# Custom TRACE level for very verbose logging (below DEBUG)
TRACE = 5
logging.addLevelName(TRACE, "TRACE")


class StateManager:
    """
    Manages local workflow state synchronized with server.

    Usage:
        state_manager = StateManager(server_url, workflow_run_id)
        state_manager.start()  # Start background sync

        # Access state for Jinja2 rendering
        state = state_manager.get_state()

        state_manager.stop()  # Stop when done
    """

    def __init__(
        self,
        server_url: str,
        workflow_run_id: str,
        poll_interval: float = 1.0,
        on_state_update: Optional[Callable[[Dict[str, Any]], None]] = None
    ):
        """
        Initialize the state manager.

        Args:
            server_url: Base URL of the workflow server
            workflow_run_id: ID of the workflow to track
            poll_interval: How often server polls for changes (passed to server)
            on_state_update: Optional callback when state updates
        """
        self.server_url = server_url.rstrip('/')
        self.workflow_run_id = workflow_run_id
        self.poll_interval = poll_interval
        self.on_state_update = on_state_update

        # Local state copy
        self._state: Dict[str, Any] = {}
        self._state_lock = threading.Lock()

        # Connection management
        self._running = False
        self._thread: Optional[threading.Thread] = None
        self._stop_event = threading.Event()

        # For error handling
        self._last_error: Optional[str] = None
        self._connected = False

    def start(self) -> bool:
        """
        Start the state synchronization in background thread.

        Returns True if started successfully, False if already running.
        """
        if self._running:
            return False

        self._running = True
        self._stop_event.clear()
        self._thread = threading.Thread(target=self._run_sync, daemon=True)
        self._thread.start()

        return True

    def stop(self):
        """Stop the state synchronization."""
        self._stop_event.set()
        self._running = False

        if self._thread and self._thread.is_alive():
            self._thread.join(timeout=2.0)

    def get_state(self) -> Dict[str, Any]:
        """
        Get a copy of the current state.

        Thread-safe - can be called from any thread.
        """
        with self._state_lock:
            return self._state.copy()

    def get_value(self, key: str, default: Any = None) -> Any:
        """
        Get a specific value from state.

        Args:
            key: State key to retrieve
            default: Default value if key not found
        """
        with self._state_lock:
            return self._state.get(key, default)

    def is_connected(self) -> bool:
        """Check if connected to state stream."""
        return self._connected

    def get_last_error(self) -> Optional[str]:
        """Get the last error message, if any."""
        return self._last_error

    def fetch_state_sync(self) -> Dict[str, Any]:
        """
        Synchronously fetch current state from server.

        Useful for one-time state fetch without streaming.
        """
        import requests

        try:
            response = requests.get(
                f"{self.server_url}/workflow/{self.workflow_run_id}/state",
                timeout=10
            )

            if response.status_code == 200:
                data = response.json()
                state = data.get("state", {})

                with self._state_lock:
                    self._state = state

                return state
            else:
                self._last_error = f"HTTP {response.status_code}: {response.text}"
                return {}

        except Exception as e:
            self._last_error = str(e)
            return {}

    def _run_sync(self):
        """Background thread that maintains SSE connection and updates state."""
        import requests

        _logger.log(TRACE, f"[StateManager] Starting sync for workflow {self.workflow_run_id[:8]}...")

        while not self._stop_event.is_set():
            try:
                self._connect_and_stream()
            except Exception as e:
                self._last_error = str(e)
                _logger.error(f"[StateManager] Error in sync: {e}")
                self._connected = False

            # If stopped, exit
            if self._stop_event.is_set():
                break

            # Wait before reconnecting
            self._stop_event.wait(timeout=2.0)

        _logger.log(TRACE, f"[StateManager] Sync stopped for workflow {self.workflow_run_id[:8]}...")

    def _connect_and_stream(self):
        """Connect to SSE stream and process events."""
        import requests

        url = f"{self.server_url}/workflow/{self.workflow_run_id}/state/stream"
        params = {"poll_interval": self.poll_interval}

        _logger.log(TRACE, f"[StateManager] Connecting to {url}")

        try:
            response = requests.get(
                url,
                params=params,
                stream=True,
                headers={"Accept": "text/event-stream"},
                timeout=300  # Long timeout for SSE
            )

            if response.status_code != 200:
                self._last_error = f"HTTP {response.status_code}"
                return

            self._connected = True
            _logger.log(TRACE, "[StateManager] Connected to state stream")

            # Parse SSE events
            event_type = None
            buffer = ""

            for chunk in response.iter_content(chunk_size=None, decode_unicode=True):
                if self._stop_event.is_set():
                    break

                if not chunk:
                    continue

                buffer += chunk

                # Process complete lines
                while "\n" in buffer:
                    line, buffer = buffer.split("\n", 1)
                    line = line.rstrip("\r")

                    # Skip SSE comments (ping messages)
                    if line.startswith(":"):
                        continue

                    if line.startswith("event:"):
                        event_type = line[6:].strip()

                    elif line.startswith("data:"):
                        try:
                            event_data = json.loads(line[5:].strip())
                            self._process_event(event_type, event_data)
                        except json.JSONDecodeError as e:
                            _logger.log(TRACE, f"[StateManager] Invalid JSON: {e}")

                    elif line == "":
                        # Empty line marks end of event
                        event_type = None

        except requests.exceptions.Timeout:
            _logger.log(TRACE, "[StateManager] Connection timeout, will reconnect")
        except requests.exceptions.ConnectionError as e:
            _logger.log(TRACE, f"[StateManager] Connection error: {e}")
            self._last_error = str(e)
        finally:
            self._connected = False

    def _process_event(self, event_type: str, data: Dict[str, Any]):
        """Process an SSE event."""
        if event_type == "state_snapshot":
            # Full state replacement
            state = data.get("state", {})
            with self._state_lock:
                self._state = state

            _logger.log(TRACE, f"[StateManager] Received state snapshot ({len(state)} keys)")

            if self.on_state_update:
                self.on_state_update(state)

        elif event_type == "state_update":
            # Incremental update
            updates = data.get("updates", {})
            changed_keys = data.get("changed_keys", [])

            with self._state_lock:
                for key, value in updates.items():
                    if value is None:
                        # Key was deleted
                        self._state.pop(key, None)
                    else:
                        self._state[key] = value

            _logger.log(TRACE, f"[StateManager] State updated: {changed_keys}")

            if self.on_state_update:
                with self._state_lock:
                    self.on_state_update(self._state.copy())

        elif event_type == "error":
            self._last_error = data.get("message", "Unknown error")
            _logger.error(f"[StateManager] Server error: {self._last_error}")


# Global state manager instance (set by workflow runner)
_global_state_manager: Optional[StateManager] = None


def get_state_manager() -> Optional[StateManager]:
    """Get the global state manager instance."""
    return _global_state_manager


def set_state_manager(manager: Optional[StateManager]):
    """Set the global state manager instance."""
    global _global_state_manager
    _global_state_manager = manager


def get_current_state() -> Dict[str, Any]:
    """
    Get current state from global state manager.

    Returns empty dict if no state manager is set.
    """
    if _global_state_manager:
        return _global_state_manager.get_state()
    return {}
