"""
Status Client - Client library for sending status updates to centralized server

Workflow processes use this to connect to the status server and send updates.
"""

import socket
import threading
import time
import json
from typing import Optional, Dict, Any

try:
    # Try absolute import first (when imported as module)
    from status.status_protocol import (
        RegisterMessage, UpdateMessage, PingMessage, DisconnectMessage,
        parse_message, get_message_type,
        MESSAGE_REGISTERED, MESSAGE_PONG, MESSAGE_ERROR
    )
except ImportError:
    # Fall back to relative import (when run from status directory)
    from status_protocol import (
        RegisterMessage, UpdateMessage, PingMessage, DisconnectMessage,
        parse_message, get_message_type,
        MESSAGE_REGISTERED, MESSAGE_PONG, MESSAGE_ERROR
    )


class StatusClient:
    """
    Client for sending status updates to centralized status server.

    Features:
    - Optional connection (gracefully handles server not running)
    - Automatic heartbeat pings
    - Non-blocking updates
    - Thread-safe
    """

    def __init__(self, status_port: Optional[int], project_folder: str, workflow_name: str):
        """
        Initialize status client

        Args:
            status_port: Port of status server (None = disabled)
            project_folder: Path to project folder
            workflow_name: Name of workflow
        """
        self.port = status_port
        self.project_folder = project_folder
        self.workflow_name = workflow_name

        self.connected = False
        self.socket: Optional[socket.socket] = None
        self.project_id: Optional[str] = None
        self.ping_interval: Optional[int] = None
        self.ping_timeout_count: Optional[int] = None

        self.ping_thread: Optional[threading.Thread] = None
        self.stop_ping = False

        self.lock = threading.Lock()

        # Debug log file
        import os
        from datetime import datetime
        self.debug_log = open(os.path.join(os.path.dirname(__file__), 'status_client_debug.log'), 'a')
        self.debug_log.write(f"\n=== Status Client Created at {datetime.now()} ===\n")
        self.debug_log.write(f"port={status_port}, project_folder={project_folder}, workflow_name={workflow_name}\n")
        self.debug_log.flush()

    def connect(self) -> bool:
        """
        Try to connect to status server.

        Returns:
            True if connected successfully, False if server not available
        """
        if self.port is None:
            return False

        try:
            # Create socket and connect
            self.socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            self.socket.settimeout(5.0)  # 5 second timeout for connection
            self.socket.connect(('localhost', self.port))

            # Send registration message
            register_msg = RegisterMessage(
                project_folder=self.project_folder,
                workflow_name=self.workflow_name
            )
            self._send_message(register_msg.to_json())

            # Wait for registration response
            response = self._receive_message()
            if not response:
                raise Exception("No response from server")

            msg_type = get_message_type(response)
            if msg_type == MESSAGE_ERROR:
                raise Exception(f"Server error: {response.get('error')}")

            if msg_type != MESSAGE_REGISTERED:
                raise Exception(f"Unexpected response type: {msg_type}")

            # Extract registration data
            self.project_id = response.get('project_id')
            self.ping_interval = response.get('ping_interval_seconds', 10)
            self.ping_timeout_count = response.get('ping_timeout_count', 3)

            if not self.project_id:
                raise Exception("No project_id in registration response")

            # Mark as connected
            self.connected = True

            # Start ping thread
            self.stop_ping = False
            self.ping_thread = threading.Thread(target=self._ping_loop, daemon=True)
            self.ping_thread.start()

            return True

        except Exception as e:
            # Server not available or connection failed - that's OK!
            # Workflow should continue without status display
            if self.socket:
                try:
                    self.socket.close()
                except:
                    pass
                self.socket = None

            self.connected = False
            return False

    def send_update(self, **kwargs):
        """
        Send status update to server.

        No-op if not connected (graceful degradation).

        Args:
            **kwargs: Status fields to update (duration, tones, theme, etc.)
        """
        from datetime import datetime
        self.debug_log.write(f"[{datetime.now()}] send_update called: connected={self.connected}, project_id={self.project_id}, updates={kwargs}\n")
        self.debug_log.flush()

        if not self.connected or not self.project_id:
            self.debug_log.write(f"[{datetime.now()}] send_update: Skipping (connected={self.connected}, project_id={self.project_id})\n")
            self.debug_log.flush()
            return

        with self.lock:
            try:
                update_msg = UpdateMessage(
                    project_id=self.project_id,
                    updates=kwargs
                )
                self.debug_log.write(f"[{datetime.now()}] send_update: Sending message: {update_msg.to_json()}\n")
                self.debug_log.flush()
                self._send_message(update_msg.to_json())
                self.debug_log.write(f"[{datetime.now()}] send_update: Message sent successfully\n")
                self.debug_log.flush()
            except Exception as e:
                # Connection lost - mark as disconnected
                self.debug_log.write(f"[{datetime.now()}] send_update: Exception during send: {e}\n")
                self.debug_log.flush()
                import traceback
                traceback.print_exc(file=self.debug_log)
                self.debug_log.flush()
                self.connected = False

    def disconnect(self, reason: str = "completed"):
        """
        Clean disconnect from server.

        Args:
            reason: Disconnect reason ("completed" | "failed" | "cancelled")
        """
        if not self.connected or not self.project_id:
            return

        # Stop ping thread
        self.stop_ping = True
        if self.ping_thread:
            self.ping_thread.join(timeout=2.0)

        with self.lock:
            try:
                # Send disconnect message
                disconnect_msg = DisconnectMessage(
                    project_id=self.project_id,
                    reason=reason
                )
                self._send_message(disconnect_msg.to_json())

                # Close socket
                if self.socket:
                    self.socket.close()

            except Exception:
                pass  # Best effort
            finally:
                self.connected = False
                self.socket = None

    def _ping_loop(self):
        """Background thread that sends periodic heartbeat pings"""
        while not self.stop_ping and self.connected:
            time.sleep(self.ping_interval)

            if self.stop_ping:
                break

            with self.lock:
                try:
                    # Send ping
                    ping_msg = PingMessage(project_id=self.project_id)
                    self._send_message(ping_msg.to_json())

                    # Wait for pong (with timeout)
                    self.socket.settimeout(2.0)
                    response = self._receive_message()

                    if response and get_message_type(response) != MESSAGE_PONG:
                        # Unexpected response
                        pass

                except Exception:
                    # Connection lost
                    self.connected = False
                    break

    def _send_message(self, message: str):
        """Send message to server (assumes lock is held)"""
        if not self.socket:
            raise Exception("Not connected")

        self.socket.sendall((message + '\n').encode('utf-8'))

    def _receive_message(self) -> Optional[Dict[str, Any]]:
        """Receive and parse message from server (assumes lock is held)"""
        if not self.socket:
            return None

        buffer = ""
        while '\n' not in buffer:
            data = self.socket.recv(4096)
            if not data:
                return None
            buffer += data.decode('utf-8')

        line = buffer.split('\n', 1)[0]
        return parse_message(line)


# Convenience wrapper for workflow integration
class StatusClientWrapper:
    """
    Wrapper that provides the same interface as StatusDisplay
    but sends updates to centralized status server.
    """

    def __init__(self, status_port: Optional[int], project_folder: str, workflow_name: str):
        self.client = StatusClient(status_port, project_folder, workflow_name)
        self.connected = False

    def start(self):
        """Start connection to status server"""
        self.connected = self.client.connect()
        if self.connected:
            return True
        return False

    def stop(self):
        """Stop connection to status server"""
        if self.connected:
            self.client.disconnect(reason="completed")

    def disconnect(self, reason: str = "completed"):
        """Disconnect from status server"""
        if self.connected:
            self.client.disconnect(reason=reason)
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

    def add_tokens(self, prompt_tokens: int, completion_tokens: int, total_tokens: int,
                   cumulative_prompt: int = None, cumulative_completion: int = None, cumulative_total: int = None):
        """
        Add token usage from an API call

        Args:
            prompt_tokens: Tokens from this call (prompt)
            completion_tokens: Tokens from this call (completion)
            total_tokens: Total tokens from this call
            cumulative_prompt: Cumulative prompt tokens (optional, defaults to prompt_tokens)
            cumulative_completion: Cumulative completion tokens (optional, defaults to completion_tokens)
            cumulative_total: Cumulative total tokens (optional, defaults to total_tokens)
        """
        updates = {
            "last_call_prompt_tokens": prompt_tokens,
            "last_call_completion_tokens": completion_tokens,
            "last_call_tokens": total_tokens,
        }

        # Use cumulative values if provided, otherwise use per-call values
        if cumulative_prompt is not None:
            updates["total_prompt_tokens"] = cumulative_prompt
            updates["total_completion_tokens"] = cumulative_completion
            updates["total_tokens"] = cumulative_total
        else:
            updates["total_prompt_tokens"] = prompt_tokens
            updates["total_completion_tokens"] = completion_tokens
            updates["total_tokens"] = total_tokens

        self.client.send_update(**updates)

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
