"""
Status Server - Centralized multi-project status monitoring

Listens for connections from workflow processes and displays their status
in a unified terminal UI.
"""

import socket
import threading
import time
import uuid
import json
import os
import sys
from typing import Dict, Optional, Any
from dataclasses import dataclass, field
from datetime import datetime

from rich.console import Console
from rich.panel import Panel
from rich.table import Table
from rich.live import Live
from rich.layout import Layout
from rich.text import Text

try:
    # Try absolute import first (when imported as module)
    from status.status_protocol import (
        MESSAGE_REGISTER, MESSAGE_UPDATE, MESSAGE_PING, MESSAGE_DISCONNECT,
        RegisteredMessage, PongMessage, ErrorMessage,
        parse_message, get_message_type
    )
except ImportError:
    # Fall back to relative import (when run from status directory)
    from status_protocol import (
        MESSAGE_REGISTER, MESSAGE_UPDATE, MESSAGE_PING, MESSAGE_DISCONNECT,
        RegisteredMessage, PongMessage, ErrorMessage,
        parse_message, get_message_type
    )


@dataclass
class ProjectState:
    """State for a single project"""
    project_id: str
    project_folder: str
    workflow_name: str
    connection: socket.socket

    # Status data
    duration: Optional[int] = None
    tones: list = field(default_factory=list)
    theme: Optional[str] = None
    brightness: Optional[str] = None
    visual_style: Optional[str] = None
    motion_strength: Optional[str] = None
    aesthetic_title: Optional[str] = None
    aesthetic_description: Optional[str] = None
    idea_title: Optional[str] = None
    idea_visual: Optional[str] = None
    current_step: Optional[str] = None
    current_step_name: Optional[str] = None

    # Token tracking
    session_prompt_tokens: int = 0
    session_completion_tokens: int = 0
    session_tokens: int = 0
    total_prompt_tokens: int = 0
    total_completion_tokens: int = 0
    total_tokens: int = 0

    # Heartbeat tracking
    last_ping: float = field(default_factory=time.time)
    state: str = "active"  # "active" | "crashed" | "completed"
    disconnect_reason: Optional[str] = None

    # Metadata
    started_at: float = field(default_factory=time.time)
    ended_at: Optional[float] = None


class StatusServer:
    """Multi-project status monitoring server"""

    def __init__(self, config_path: str = None):
        self.config = self._load_config(config_path)
        self.port = self.config['port']
        self.ping_interval = self.config['ping_interval_seconds']
        self.ping_timeout_count = self.config['ping_timeout_count']
        self.max_projects = self.config.get('max_projects', 50)

        self.projects: Dict[str, ProjectState] = {}
        self.projects_lock = threading.Lock()

        self.running = False
        self.server_socket: Optional[socket.socket] = None

        self.console = Console()
        self.live: Optional[Live] = None

        # Track which projects to show (for clearing)
        self.hidden_projects = set()

        # Debug log file
        self.debug_log = open(os.path.join(os.path.dirname(__file__), 'status_server_debug.log'), 'w')
        self.debug_log.write(f"=== Status Server Debug Log Started at {datetime.now()} ===\n")
        self.debug_log.flush()

    def _load_config(self, config_path: Optional[str]) -> Dict[str, Any]:
        """Load configuration from JSON file"""
        if config_path is None:
            config_path = os.path.join(os.path.dirname(__file__), 'status_config.json')

        try:
            with open(config_path, 'r') as f:
                return json.load(f)
        except FileNotFoundError:
            # Default config
            return {
                'port': 9876,
                'ping_interval_seconds': 10,
                'ping_timeout_count': 3,
                'max_projects': 50
            }

    def _generate_project_id(self) -> str:
        """Generate unique project ID"""
        return str(uuid.uuid4())[:8]

    def _handle_client(self, client_socket: socket.socket, addr):
        """Handle a single client connection"""
        buffer = ""
        project_id = None

        self.debug_log.write(f"[{datetime.now()}] _handle_client: New client connected from {addr}\n")
        self.debug_log.flush()

        try:
            while self.running:
                # Read data from client
                data = client_socket.recv(4096)
                if not data:
                    self.debug_log.write(f"[{datetime.now()}] _handle_client: No data received, connection closed\n")
                    self.debug_log.flush()
                    break

                buffer += data.decode('utf-8')
                self.debug_log.write(f"[{datetime.now()}] _handle_client: Received {len(data)} bytes, buffer size={len(buffer)}\n")
                self.debug_log.flush()

                # Process complete messages (newline-delimited)
                while '\n' in buffer:
                    line, buffer = buffer.split('\n', 1)
                    if not line.strip():
                        continue

                    self.debug_log.write(f"[{datetime.now()}] _handle_client: Processing message: {line[:100]}...\n")
                    self.debug_log.flush()

                    try:
                        message = parse_message(line)
                        msg_type = get_message_type(message)

                        self.debug_log.write(f"[{datetime.now()}] _handle_client: Message type: {msg_type}\n")
                        self.debug_log.flush()

                        if msg_type == MESSAGE_REGISTER:
                            project_id = self._handle_register(client_socket, message)
                        elif msg_type == MESSAGE_UPDATE:
                            self.debug_log.write(f"[{datetime.now()}] _handle_client: Calling _handle_update\n")
                            self.debug_log.flush()
                            self._handle_update(message)
                        elif msg_type == MESSAGE_PING:
                            self._handle_ping(client_socket, message)
                        elif msg_type == MESSAGE_DISCONNECT:
                            self._handle_disconnect(message)
                            break
                        else:
                            self._send_error(client_socket, f"Unknown message type: {msg_type}")

                    except Exception as e:
                        self.debug_log.write(f"[{datetime.now()}] _handle_client: Exception processing message: {e}\n")
                        self.debug_log.flush()
                        import traceback
                        traceback.print_exc(file=self.debug_log)
                        self.debug_log.flush()
                        self._send_error(client_socket, f"Error processing message: {e}")

        except Exception as e:
            self.debug_log.write(f"[{datetime.now()}] _handle_client: Connection error: {e}\n")
            self.debug_log.flush()
            pass  # Connection error, client probably disconnected

        finally:
            # Clean up on disconnect
            if project_id:
                with self.projects_lock:
                    if project_id in self.projects:
                        # Don't remove, just mark as disconnected
                        # (keeps status visible for debugging)
                        pass

            try:
                client_socket.close()
            except:
                pass

    def _handle_register(self, client_socket: socket.socket, message: Dict[str, Any]) -> str:
        """Handle project registration"""
        project_folder = message.get('project_folder', 'Unknown')
        workflow_name = message.get('workflow_name', 'Unknown Workflow')

        # Generate project ID
        project_id = self._generate_project_id()

        # Create project state
        project = ProjectState(
            project_id=project_id,
            project_folder=project_folder,
            workflow_name=workflow_name,
            connection=client_socket
        )

        with self.projects_lock:
            self.projects[project_id] = project

        # Send registration response
        response = RegisteredMessage(
            project_id=project_id,
            ping_interval_seconds=self.ping_interval,
            ping_timeout_count=self.ping_timeout_count
        )
        self._send_message(client_socket, response.to_json())

        return project_id

    def _handle_update(self, message: Dict[str, Any]):
        """Handle status update"""
        project_id = message.get('project_id')
        updates = message.get('updates', {})

        self.debug_log.write(f"[{datetime.now()}] Server._handle_update: project_id={project_id}, updates={updates}\n")
        self.debug_log.flush()

        if not project_id:
            self.debug_log.write(f"[{datetime.now()}] Server._handle_update: No project_id, skipping\n")
            self.debug_log.flush()
            return

        with self.projects_lock:
            project = self.projects.get(project_id)
            if not project:
                self.debug_log.write(f"[{datetime.now()}] Server._handle_update: Project {project_id} not found in projects dict\n")
                self.debug_log.flush()
                return

            # Apply updates to project state
            self.debug_log.write(f"[{datetime.now()}] Server._handle_update: Applying {len(updates)} updates to project {project_id}\n")
            for key, value in updates.items():
                if hasattr(project, key):
                    self.debug_log.write(f"[{datetime.now()}] Server._handle_update: Setting {key}={value}\n")
                    setattr(project, key, value)
                else:
                    self.debug_log.write(f"[{datetime.now()}] Server._handle_update: Project doesn't have attribute '{key}', skipping\n")
            self.debug_log.flush()

    def _handle_ping(self, client_socket: socket.socket, message: Dict[str, Any]):
        """Handle heartbeat ping"""
        project_id = message.get('project_id')

        if not project_id:
            return

        with self.projects_lock:
            project = self.projects.get(project_id)
            if project:
                project.last_ping = time.time()
                if project.state == "crashed":
                    # Recovered!
                    project.state = "active"

        # Send pong response
        pong = PongMessage()
        self._send_message(client_socket, pong.to_json())

    def _handle_disconnect(self, message: Dict[str, Any]):
        """Handle clean disconnect"""
        project_id = message.get('project_id')
        reason = message.get('reason', 'completed')

        if not project_id:
            return

        with self.projects_lock:
            project = self.projects.get(project_id)
            if project:
                project.state = "completed" if reason == "completed" else "failed"
                project.disconnect_reason = reason
                project.ended_at = time.time()

    def _send_message(self, client_socket: socket.socket, message: str):
        """Send message to client"""
        try:
            client_socket.sendall((message + '\n').encode('utf-8'))
        except:
            pass  # Client disconnected

    def _send_error(self, client_socket: socket.socket, error: str):
        """Send error message to client"""
        error_msg = ErrorMessage(error=error)
        self._send_message(client_socket, error_msg.to_json())

    def _monitor_heartbeats(self):
        """Background thread to monitor heartbeats and detect crashes"""
        while self.running:
            current_time = time.time()
            timeout_threshold = self.ping_interval * self.ping_timeout_count

            with self.projects_lock:
                for project in self.projects.values():
                    if project.state == "active":
                        time_since_ping = current_time - project.last_ping
                        if time_since_ping > timeout_threshold:
                            # Mark as crashed
                            project.state = "crashed"
                            project.ended_at = current_time

            time.sleep(self.ping_interval)

    def _build_project_panel(self, project: ProjectState) -> Panel:
        """Build Rich panel for a single project"""
        table = Table.grid(padding=(0, 1))
        table.add_column(justify="left")

        # Status indicator
        if project.state == "active":
            status_text = "[green]● ACTIVE[/green]"
        elif project.state == "crashed":
            time_since = time.time() - project.last_ping
            status_text = f"[red]⚠ CRASHED[/red] (last seen {int(time_since)}s ago)"
        elif project.state == "completed":
            status_text = "[blue]✓ COMPLETED[/blue]"
        else:
            status_text = f"[yellow]● {project.state.upper()}[/yellow]"

        table.add_row(f"{status_text} | [cyan]ID:[/cyan] {project.project_id}")

        # Project info
        table.add_row(f"[dim]Folder:[/dim] {project.project_folder}")

        # Duration, Theme
        if project.duration or project.theme:
            parts = []
            if project.duration:
                parts.append(f"[cyan]Duration:[/cyan] {project.duration}s")
            if project.theme:
                parts.append(f"[cyan]Theme:[/cyan] {self._truncate(project.theme, 30)}")
            table.add_row(" | ".join(parts))

        # Tones
        if project.tones:
            tones_str = ", ".join(project.tones)
            table.add_row(f"[cyan]Tones:[/cyan] {self._truncate(tones_str, 60)}")

        # Visual settings
        style_parts = []
        if project.brightness:
            style_parts.append(f"[cyan]Brightness:[/cyan] {project.brightness}")
        if project.visual_style:
            style_parts.append(f"[cyan]Style:[/cyan] {project.visual_style}")
        if project.motion_strength:
            style_parts.append(f"[cyan]Motion:[/cyan] {project.motion_strength}")
        if style_parts:
            table.add_row(" | ".join(style_parts))

        # Aesthetic
        if project.aesthetic_title:
            table.add_row(f"[cyan]Aesthetic:[/cyan] {self._truncate(project.aesthetic_title, 60)}")

        # Idea
        if project.idea_title:
            table.add_row(f"[cyan]Idea:[/cyan] {self._truncate(project.idea_title, 60)}")

        # Current step
        if project.current_step_name:
            table.add_row(f"[yellow]Current:[/yellow] {project.current_step_name}")

        # Tokens
        if project.total_tokens > 0:
            token_text = (
                f"[cyan]Tokens:[/cyan] "
                f"{project.total_prompt_tokens:,} prompt | "
                f"{project.total_completion_tokens:,} completion | "
                f"[bold]{project.total_tokens:,}[/bold] total"
            )
            table.add_row(token_text)

        # Elapsed time
        if project.state == "active":
            elapsed = int(time.time() - project.started_at)
            table.add_row(f"[dim]Running for {elapsed}s[/dim]")
        elif project.ended_at:
            elapsed = int(project.ended_at - project.started_at)
            table.add_row(f"[dim]Ran for {elapsed}s[/dim]")

        # Panel styling based on state
        if project.state == "active":
            border_style = "green"
        elif project.state == "crashed":
            border_style = "red"
        elif project.state == "completed":
            border_style = "blue"
        else:
            border_style = "yellow"

        return Panel(
            table,
            title=f"[bold]{project.workflow_name}[/bold]",
            border_style=border_style,
            padding=(0, 1)
        )

    def _truncate(self, text: str, max_len: int) -> str:
        """Truncate text with ellipsis"""
        if not text or len(text) <= max_len:
            return text or ""
        return text[:max_len-3] + "..."

    def _build_ui(self) -> Layout:
        """Build the complete UI"""
        layout = Layout()

        with self.projects_lock:
            visible_projects = [
                p for p in self.projects.values()
                if p.project_id not in self.hidden_projects
            ]

        if not visible_projects:
            # No projects
            empty_panel = Panel(
                "[dim]No active projects\n\nWaiting for workflow connections...[/dim]",
                title="[bold]Status Server[/bold]",
                border_style="blue"
            )
            layout.update(empty_panel)
        else:
            # Build panels for each project
            panels = []
            for project in visible_projects:
                panels.append(self._build_project_panel(project))

            # Create vertical layout
            if len(panels) == 1:
                layout.update(panels[0])
            else:
                # Split into sections
                layout.split_column(*[Layout(p, size=None) for p in panels])

        return layout

    def _accept_connections(self):
        """Accept incoming client connections"""
        while self.running:
            try:
                self.server_socket.settimeout(1.0)  # Allow periodic checks
                client_socket, addr = self.server_socket.accept()

                # Handle client in separate thread
                client_thread = threading.Thread(
                    target=self._handle_client,
                    args=(client_socket, addr),
                    daemon=True
                )
                client_thread.start()

            except socket.timeout:
                continue
            except Exception as e:
                if self.running:
                    print(f"Error accepting connection: {e}", file=sys.stderr)

    def run(self):
        """Start the status server"""
        # Create server socket
        self.server_socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self.server_socket.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)

        try:
            self.server_socket.bind(('localhost', self.port))
            self.server_socket.listen(self.max_projects)

            self.running = True

            print(f"Status server started on port {self.port}")
            print(f"Ping interval: {self.ping_interval}s, Timeout after {self.ping_timeout_count} missed pings")
            print("Press Ctrl+C to stop\n")

            # Start heartbeat monitoring thread
            monitor_thread = threading.Thread(target=self._monitor_heartbeats, daemon=True)
            monitor_thread.start()

            # Start connection acceptance thread
            accept_thread = threading.Thread(target=self._accept_connections, daemon=True)
            accept_thread.start()

            # Start Live display
            with Live(self._build_ui(), console=self.console, refresh_per_second=2) as live:
                self.live = live

                # Update UI loop
                while self.running:
                    time.sleep(0.5)
                    live.update(self._build_ui())

        except KeyboardInterrupt:
            print("\nShutting down...")
        except Exception as e:
            print(f"Server error: {e}", file=sys.stderr)
        finally:
            self.running = False
            if self.server_socket:
                self.server_socket.close()


def main():
    """Main entry point"""
    # Force UTF-8 encoding for Windows
    if sys.platform == 'win32':
        import io
        sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')
        sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding='utf-8', errors='replace')

    config_path = None
    if len(sys.argv) > 1:
        config_path = sys.argv[1]

    server = StatusServer(config_path=config_path)
    server.run()


if __name__ == '__main__':
    main()
