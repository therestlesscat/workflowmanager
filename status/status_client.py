"""
Status Client - HTTP client for sending status updates to workflow API server.

Workflow processes use this to send status updates via HTTP API.
"""

import requests
from typing import Optional, Dict, Any


class StatusClient:
    """
    Client for sending status updates to workflow API server via HTTP.

    Features:
    - Optional connection (gracefully handles server not running)
    - Non-blocking updates
    - Thread-safe (uses requests)
    """

    def __init__(self, server_url: str, workflow_id: str):
        """
        Initialize status client

        Args:
            server_url: URL of workflow API server (e.g., http://localhost:8000)
            workflow_id: ID of the workflow to update
        """
        self.server_url = server_url.rstrip('/')
        self.workflow_id = workflow_id
        self.connected = False

    def connect(self) -> bool:
        """
        Test connection to server.

        Returns:
            True if server is available, False otherwise
        """
        try:
            response = requests.get(f"{self.server_url}/health", timeout=5)
            self.connected = response.status_code == 200
            return self.connected
        except:
            self.connected = False
            return False

    def send_update(self, **kwargs):
        """
        Send status update to server.

        No-op if not connected (graceful degradation).

        Args:
            **kwargs: Status fields to update (duration, tones, theme, etc.)
        """
        if not self.connected:
            return

        try:
            requests.post(
                f"{self.server_url}/workflow/{self.workflow_id}/status-update",
                json=kwargs,
                timeout=5
            )
        except:
            pass  # Best effort

    def send_tokens(
        self,
        last_call_tokens: Dict[str, Any],
        session_tokens: Dict[str, Any],
        total_tokens: Dict[str, Any]
    ):
        """
        Send token usage update to server.

        Args:
            last_call_tokens: Token usage for last API call
            session_tokens: Cumulative session tokens
            total_tokens: All-time total tokens
        """
        if not self.connected:
            return

        try:
            requests.post(
                f"{self.server_url}/workflow/{self.workflow_id}/token-update",
                json={
                    "last_call_tokens": last_call_tokens,
                    "session_tokens": session_tokens,
                    "total_tokens": total_tokens
                },
                timeout=5
            )
        except:
            pass  # Best effort

    def disconnect(self, reason: str = "completed"):
        """Mark as disconnected (no-op for HTTP client)"""
        self.connected = False


class StatusClientWrapper:
    """
    Wrapper that provides the same interface as old StatusDisplay
    but sends updates via HTTP API.
    """

    def __init__(self, server_url: str, workflow_id: str):
        self.client = StatusClient(server_url, workflow_id)
        self.connected = False

    def start(self):
        """Start connection to status server"""
        self.connected = self.client.connect()
        return self.connected

    def stop(self):
        """Stop connection"""
        self.client.disconnect()
        self.connected = False

    def disconnect(self, reason: str = "completed"):
        """Disconnect from status server"""
        self.client.disconnect(reason)
        self.connected = False

    def set_duration(self, duration: int):
        """Set video duration"""
        self.client.send_update(duration=duration)

    def set_tones(self, tones: list):
        """Set selected emotional tones"""
        self.client.send_update(tones=tones if isinstance(tones, list) else [tones])

    def set_theme(self, theme: str):
        """Set selected theme"""
        self.client.send_update(theme=theme)

    def set_brightness(self, brightness: str):
        """Set brightness level"""
        self.client.send_update(brightness=brightness)

    def set_visual_style(self, style: str):
        """Set visual style"""
        self.client.send_update(visual_style=style)

    def set_motion_strength(self, strength: str):
        """Set motion strength"""
        self.client.send_update(motion_strength=strength)

    def set_aesthetic(self, title: str, description: str = None, emotional_summary: str = None):
        """Set selected aesthetic concept"""
        updates = {"aesthetic_title": title}
        if description is not None:
            updates["aesthetic_description"] = description
        if emotional_summary is not None:
            updates["aesthetic_emotional_summary"] = emotional_summary
        self.client.send_update(**updates)

    def set_idea(self, title: str, visual: str = None, emotional_summary: str = None):
        """Set selected idea"""
        updates = {"idea_title": title}
        if visual is not None:
            updates["idea_visual"] = visual
        if emotional_summary is not None:
            updates["idea_emotional_summary"] = emotional_summary
        self.client.send_update(**updates)

    def set_current_step(self, step_id: str, step_name: str):
        """Set current workflow step"""
        self.client.send_update(
            current_step=step_id,
            current_step_name=step_name
        )

    def add_tokens(self, last_call_tokens: dict, session_tokens: dict, total_tokens: dict):
        """
        Add token usage from an API call with per-model tracking

        Args:
            last_call_tokens: {"total": int, "by_model": [...]}
            session_tokens: {"total": int, "by_model": [...]}
            total_tokens: {"total": int, "by_model": [...]}
        """
        self.client.send_tokens(last_call_tokens, session_tokens, total_tokens)

    def load_state(self, state_data: Dict[str, Any]):
        """Load status display state from workflow resume data"""
        if isinstance(state_data, dict):
            self.client.send_update(**state_data)

    def get_state(self) -> Dict[str, Any]:
        """Get current status display state (not applicable for client)"""
        return {}

    def update(self, force_print=False):
        """Update (compatibility - no-op)"""
        pass

    def reset_session_tokens(self):
        """Reset session token counters (not applicable for client)"""
        pass

    def reset_all_tokens(self):
        """Reset all token counters (not applicable for client)"""
        pass
