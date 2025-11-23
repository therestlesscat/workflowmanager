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
    aesthetic_emotional_summary: Optional[str] = None
    idea_title: Optional[str] = None
    idea_visual: Optional[str] = None
    idea_emotional_summary: Optional[str] = None
    current_step: Optional[str] = None
    current_step_name: Optional[str] = None

    # Token tracking (backwards compatibility - old format)
    last_call_prompt_tokens: int = 0
    last_call_completion_tokens: int = 0
    last_call_tokens: int = 0
    session_prompt_tokens: int = 0
    session_completion_tokens: int = 0
    session_tokens: int = 0
    total_prompt_tokens: int = 0
    total_completion_tokens: int = 0
    total_tokens: int = 0

    # NEW: Per-model token tracking
    last_call_tokens_detailed: Optional[dict] = None  # {"total": int, "by_model": [...]}
    session_tokens_detailed: Optional[dict] = None
    total_tokens_detailed: Optional[dict] = None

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

        # Command message for display
        self.command_message = ""
        self.command_message_lock = threading.Lock()

        # Input lock - prevents UI updates while user is typing
        self.input_lock = threading.Lock()
        self.waiting_for_input = False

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

    def _calculate_cost(self, model: str, prompt_tokens: int, completion_tokens: int, cached_tokens: int = 0) -> dict:
        """Calculate cost for given model and tokens, including cached tokens"""
        token_costs = self.config.get('token_cost', [])

        # Find model in config
        for entry in token_costs:
            if entry['model'] == model:
                prompt_cost_per_token = entry['prompt']['cost'] / entry['prompt']['token_count']
                completion_cost_per_token = entry['completion']['cost'] / entry['completion']['token_count']

                prompt_cost = prompt_tokens * prompt_cost_per_token
                completion_cost = completion_tokens * completion_cost_per_token
                # Cached tokens are 90% cheaper (10% of normal cost)
                cached_cost_per_token = prompt_cost_per_token * 0.1
                cached_cost = cached_tokens * cached_cost_per_token


                return {
                    'prompt_cost': prompt_cost,
                    'completion_cost': completion_cost,
                    'total_cost': prompt_cost + completion_cost
                }

        # Fallback to old method if model not found
        total_tokens = prompt_tokens + completion_tokens
        cost_per_1k = self.config.get('token_cost_per_1k', 0.001)
        total_cost = (total_tokens / 1000) * cost_per_1k

        # Estimate split
        prompt_ratio = prompt_tokens / total_tokens if total_tokens > 0 else 0.5
        return {
            'prompt_cost': total_cost * prompt_ratio,
            'completion_cost': total_cost * (1 - prompt_ratio),
            'cached_cost': 0,
            'total_cost': total_cost
        }

    def _format_token_line(self, token_dict: dict, token_type: str) -> str:
        """
        Format token line: type[model1: tokens ($cost), model2: tokens ($cost)]

        Args:
            token_dict: {"total": int, "by_model": [{"model": str, "prompt": int, "completion": int, "total": int}]}
            token_type: "prompt" | "completion" | "total" | "cached"

        Returns:
            Formatted string like "prompt[gpt-4o: 1000 ($0.0025), gpt-4o-mini: 500 ($0.00008)]"
        """
        if not token_dict or not token_dict.get('by_model'):
            return f"{token_type}[0 ($0.00)]"

        parts = []
        for entry in token_dict['by_model']:
            model = entry['model']

            if token_type == "prompt":
                tokens = entry.get('prompt', 0)
                cost = self._calculate_cost(model, tokens, 0)['prompt_cost']
            elif token_type == "completion":
                tokens = entry.get('completion', 0)
                cost = self._calculate_cost(model, 0, tokens)['completion_cost']
            elif token_type == "cached":
                tokens = entry.get('cached', 0)
                cost = self._calculate_cost(model, 0, 0, tokens)['cached_cost']
            else:  # total
                tokens = entry.get('total', 0)
                prompt_tokens = entry.get('prompt', 0)
                completion_tokens = entry.get('completion', 0)
                cached_tokens = entry.get('cached', 0)
                cost = self._calculate_cost(model, prompt_tokens, completion_tokens, cached_tokens)['total_cost']

            parts.append(f"{model}: {tokens:,} (${cost:.6f})")

        return f"{token_type}[{', '.join(parts)}]"

    def _handle_client(self, client_socket: socket.socket, addr):
        """Handle a single client connection"""
        buffer = ""
        project_id = None

        self.debug_log.write(f"[{datetime.now()}] _handle_client: New client connected from {addr}\n")
        self.debug_log.flush()

        try:
            while self.running:
                # Read data from client
                self.debug_log.write(f"[{datetime.now()}] _handle_client: Calling recv()...
")
                self.debug_log.flush()
                data = client_socket.recv(4096)
                self.debug_log.write(f"[{datetime.now()}] _handle_client: recv() returned {len(data) if data else 0} bytes
")
                self.debug_log.flush()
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

    def _build_project_panel(self, project: ProjectState, position: int = None) -> Panel:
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
            table.add_row(f"[cyan]Aesthetic:[/cyan] {project.aesthetic_title}")
            if project.aesthetic_description:
                table.add_row(f"  [dim]Description:[/dim] {project.aesthetic_description}")
            if project.aesthetic_emotional_summary:
                table.add_row(f"  [dim]Emotional:[/dim] {project.aesthetic_emotional_summary}")

        # Idea
        if project.idea_title:
            table.add_row(f"[cyan]Idea:[/cyan] {project.idea_title}")
            if project.idea_visual:
                table.add_row(f"  [dim]Visual:[/dim] {project.idea_visual}")
            if project.idea_emotional_summary:
                table.add_row(f"  [dim]Emotional:[/dim] {project.idea_emotional_summary}")

        # Current step
        if project.current_step_name:
            table.add_row(f"[yellow]Current:[/yellow] {project.current_step_name}")

        # Tokens - use new format if available, fallback to old
        if project.total_tokens_detailed and project.total_tokens_detailed.get('by_model'):
            # NEW FORMAT: Per-model breakdown
            # Last Call
            if project.last_call_tokens_detailed and project.last_call_tokens_detailed.get('total', 0) > 0:
                prompt_line = self._format_token_line(project.last_call_tokens_detailed, "prompt")
                completion_line = self._format_token_line(project.last_call_tokens_detailed, "completion")
                cached_line = self._format_token_line(project.last_call_tokens_detailed, "cached")
                total_line = self._format_token_line(project.last_call_tokens_detailed, "total")
                table.add_row(f"[cyan]Last Call:[/cyan] {prompt_line} {completion_line} {cached_line} {total_line}")

            # Session
            if project.session_tokens_detailed and project.session_tokens_detailed.get('total', 0) > 0:
                prompt_line = self._format_token_line(project.session_tokens_detailed, "prompt")
                completion_line = self._format_token_line(project.session_tokens_detailed, "completion")
                cached_line = self._format_token_line(project.session_tokens_detailed, "cached")
                total_line = self._format_token_line(project.session_tokens_detailed, "total")
                table.add_row(f"[cyan]Session:[/cyan] {prompt_line} {completion_line} {cached_line} {total_line}")

            # Total
            if project.total_tokens_detailed.get('total', 0) > 0:
                prompt_line = self._format_token_line(project.total_tokens_detailed, "prompt")
                completion_line = self._format_token_line(project.total_tokens_detailed, "completion")
                cached_line = self._format_token_line(project.total_tokens_detailed, "cached")
                total_line = self._format_token_line(project.total_tokens_detailed, "total")
                table.add_row(f"[cyan]Total:[/cyan] {prompt_line} {completion_line} {cached_line} {total_line}")

        elif project.total_tokens > 0:
            # OLD FORMAT: Backwards compatibility
            # Last API call tokens
            if project.last_call_tokens > 0:
                last_call_text = (
                    f"[cyan]Last Call:[/cyan] "
                    f"{project.last_call_prompt_tokens:,} prompt | "
                    f"{project.last_call_completion_tokens:,} completion | "
                    f"{project.last_call_tokens:,} total"
                )
                table.add_row(last_call_text)

            # Total tokens
            token_text = (
                f"[cyan]Total Tokens:[/cyan] "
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

        # Include project ID prefix and position number in title for easy reference
        if position:
            title = f"[bold]#{position}[/bold] [bold]{project.workflow_name}[/bold] [dim]({project.project_id[:8]})[/dim]"
        else:
            title = f"[bold]{project.workflow_name}[/bold] [dim]({project.project_id[:8]})[/dim]"

        return Panel(
            table,
            title=title,
            border_style=border_style,
            padding=(0, 1)
        )

    def _truncate(self, text: str, max_len: int) -> str:
        """Truncate text with ellipsis"""
        if not text or len(text) <= max_len:
            return text or ""
        return text[:max_len-3] + "..."

    def _set_command_message(self, message: str, duration: float = 3.0):
        """Set command feedback message (auto-clears after duration)"""
        with self.command_message_lock:
            self.command_message = message

        # Clear message after duration
        def clear_message():
            time.sleep(duration)
            with self.command_message_lock:
                self.command_message = ""

        threading.Thread(target=clear_message, daemon=True).start()

    def _handle_command(self, command: str):
        """Handle user command"""
        command = command.strip().lower()

        if not command:
            return

        # Parse command
        parts = command.split()
        cmd = parts[0]

        if cmd == "help":
            self._command_help()
        elif cmd == "clear":
            if len(parts) < 2:
                self._set_command_message("Usage: clear [completed|crashed|all]")
            else:
                self._command_clear(parts[1])
        elif cmd == "remove":
            if len(parts) < 2:
                self._set_command_message("Usage: remove <project_id>")
            else:
                self._command_remove(parts[1])
        elif cmd == "list":
            self._command_list()
        else:
            self._set_command_message(f"Unknown command: {cmd}. Type 'help' for available commands.")

    def _command_help(self):
        """Show help message"""
        help_text = (
            "Available commands:\n"
            "  help                - Show this help\n"
            "  clear completed     - Remove all completed projects\n"
            "  clear crashed       - Remove all crashed projects\n"
            "  clear all           - Remove all completed and crashed projects\n"
            "  remove <id|#>       - Remove project by ID (first 8 chars) or position number\n"
            "                        Example: remove 68b274a9  OR  remove 1\n"
            "  list                - List all project IDs"
        )
        # Print to console (below the Live display)
        self.console.print(Panel(help_text, title="Help", border_style="cyan"))

    def _command_clear(self, target: str):
        """Clear projects by state"""
        removed_count = 0

        with self.projects_lock:
            if target == "completed":
                for project_id, project in list(self.projects.items()):
                    if project.state == "completed":
                        self.hidden_projects.add(project_id)
                        removed_count += 1
                self._set_command_message(f"Cleared {removed_count} completed project(s)")

            elif target == "crashed":
                for project_id, project in list(self.projects.items()):
                    if project.state == "crashed":
                        self.hidden_projects.add(project_id)
                        removed_count += 1
                self._set_command_message(f"Cleared {removed_count} crashed project(s)")

            elif target == "all":
                for project_id, project in list(self.projects.items()):
                    if project.state in ("completed", "crashed"):
                        self.hidden_projects.add(project_id)
                        removed_count += 1
                self._set_command_message(f"Cleared {removed_count} project(s)")

            else:
                self._set_command_message(f"Unknown target: {target}. Use: completed, crashed, or all")

    def _command_remove(self, identifier: str):
        """Remove specific project by ID prefix or position number"""
        with self.projects_lock:
            # Check if identifier is a number (position)
            if identifier.isdigit():
                position = int(identifier)
                visible_projects = [
                    p for p in self.projects.values()
                    if p.project_id not in self.hidden_projects
                ]

                if position < 1 or position > len(visible_projects):
                    self._set_command_message(f"Invalid position {position}. Use 1-{len(visible_projects)}")
                    return

                # Get project at this position (1-indexed)
                project = visible_projects[position - 1]
                self.hidden_projects.add(project.project_id)
                self._set_command_message(f"Removed project #{position} ({project.project_id[:8]})")
            else:
                # Find matching project by ID prefix
                matches = [
                    pid for pid in self.projects.keys()
                    if pid.startswith(identifier)
                ]

                if len(matches) == 0:
                    self._set_command_message(f"No project found with ID starting with '{identifier}'")
                elif len(matches) > 1:
                    self._set_command_message(f"Ambiguous ID '{identifier}' matches {len(matches)} projects")
                else:
                    project_id = matches[0]
                    self.hidden_projects.add(project_id)
                    self._set_command_message(f"Removed project {project_id[:8]}")

    def _command_list(self):
        """List all project IDs"""
        with self.projects_lock:
            if not self.projects:
                self.console.print("[dim]No projects[/dim]")
                return

            table = Table(title="Projects")
            table.add_column("ID", style="cyan")
            table.add_column("Folder", style="green")
            table.add_column("State", style="yellow")

            for project in self.projects.values():
                hidden = " (hidden)" if project.project_id in self.hidden_projects else ""
                table.add_row(
                    project.project_id[:8],
                    project.project_folder,
                    project.state + hidden
                )

            self.console.print(table)

    def _read_commands(self):
        """Main thread reads commands using standard input()"""
        import sys

        while self.running:
            try:
                # Mark that we're waiting for input (prevents UI updates)
                with self.input_lock:
                    self.waiting_for_input = True

                # Position cursor at bottom line before reading input
                # This prevents scrolling when typing
                try:
                    import shutil
                    term_height = shutil.get_terminal_size().lines
                    # Move cursor to bottom line
                    sys.stdout.write(f'\033[{term_height};1H')  # Row=term_height, Col=1
                    sys.stdout.write('\033[K')  # Clear the line
                    sys.stdout.write('\033[33;1m>\033[0m ')  # Yellow bold prompt
                    sys.stdout.flush()
                except:
                    pass

                # Use standard input() - UI updates are paused while typing
                command = input()

                # Mark that we're done with input
                with self.input_lock:
                    self.waiting_for_input = False

                if command.strip():
                    self._handle_command(command.strip())

            except EOFError:
                # stdin closed
                break
            except KeyboardInterrupt:
                # Ctrl+C to stop
                self.running = False
                break
            except Exception as e:
                # Don't crash on errors
                with self.input_lock:
                    self.waiting_for_input = False
                self._set_command_message(f"Error: {e}")

    def _build_ui(self) -> Layout:
        """Build the complete UI"""
        layout = Layout()

        with self.projects_lock:
            visible_projects = [
                p for p in self.projects.values()
                if p.project_id not in self.hidden_projects
            ]

        # Build header with command instructions
        header_text = Text()
        header_text.append("Status Server", style="bold cyan")
        header_text.append(" | Commands: ", style="dim")
        header_text.append("help", style="yellow")
        header_text.append(", ", style="dim")
        header_text.append("clear completed", style="yellow")
        header_text.append(", ", style="dim")
        header_text.append("clear crashed", style="yellow")
        header_text.append(", ", style="dim")
        header_text.append("remove <id|#>", style="yellow")

        with self.command_message_lock:
            if self.command_message:
                header_text.append(f"\n{self.command_message}", style="green bold")

        header_panel = Panel(header_text, border_style="cyan", padding=(0, 1))

        # Build footer with input prompt reminder
        footer_text = Text()
        footer_text.append("Type commands below (↓) at the ", style="dim")
        footer_text.append("> ", style="bold yellow")
        footer_text.append("prompt", style="dim")
        footer_panel = Panel(footer_text, border_style="dim", padding=(0, 1))

        if not visible_projects:
            # No projects
            empty_panel = Panel(
                "[dim]No active projects\n\nWaiting for workflow connections...[/dim]",
                title="[bold]Projects[/bold]",
                border_style="blue"
            )
            layout.split_column(
                Layout(header_panel, size=4),
                Layout(empty_panel),
                Layout(footer_panel, size=3)
            )
        else:
            # Build panels for each project
            panels = []
            for idx, project in enumerate(visible_projects, 1):
                panels.append(self._build_project_panel(project, idx))

            # Create layout with header and projects
            projects_layout = Layout()
            if len(panels) == 1:
                projects_layout.update(panels[0])
            else:
                # Split into sections
                projects_layout.split_column(*[Layout(p, size=None) for p in panels])

            layout.split_column(
                Layout(header_panel, size=4),
                projects_layout,
                Layout(footer_panel, size=3)
            )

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

    def _ui_update_loop(self):
        """Background thread to update display periodically"""
        last_ui = None
        first_run = True

        while self.running:
            # On first run, display immediately. Otherwise wait 1 second
            if not first_run:
                time.sleep(1.0)
            first_run = False

            try:
                # Don't update if user is typing
                with self.input_lock:
                    if self.waiting_for_input:
                        continue

                current_ui = self._build_ui()

                # Only update if UI has changed to reduce flicker
                # Convert to string for comparison
                current_str = str(current_ui)
                if current_str != last_ui:
                    import sys

                    # Get terminal height
                    try:
                        import shutil
                        term_height = shutil.get_terminal_size().lines
                        # Reserve bottom 2 lines for input
                        max_lines = term_height - 2
                    except:
                        term_height = 40
                        max_lines = 38

                    # Save cursor position
                    sys.stdout.write('\033[s')

                    # Set scrolling region to exclude bottom 2 lines
                    sys.stdout.write(f'\033[1;{max_lines}r')

                    # Move cursor to top-left and clear screen from there
                    sys.stdout.write('\033[H')  # Move cursor to home (0,0)
                    sys.stdout.write('\033[J')  # Clear from cursor to end of screen
                    sys.stdout.flush()

                    # Print the UI using a temporary console to capture output
                    from io import StringIO
                    from rich.console import Console as TempConsole

                    temp_output = StringIO()
                    temp_console = TempConsole(file=temp_output, force_terminal=True, width=self.console.width)
                    temp_console.print(current_ui)

                    # Get the rendered output and limit lines
                    output_lines = temp_output.getvalue().split('\n')
                    if len(output_lines) > max_lines:
                        output_lines = output_lines[:max_lines]

                    # Print the limited output directly
                    sys.stdout.write('\n'.join(output_lines))

                    # Reset scrolling region to full screen
                    sys.stdout.write(f'\033[1;{term_height}r')

                    # Position cursor at bottom line for input prompt
                    sys.stdout.write(f'\033[{term_height};1H')  # Move to bottom line
                    sys.stdout.write('\033[K')  # Clear the line
                    sys.stdout.write('\033[33;1m>\033[0m ')  # Yellow bold prompt
                    sys.stdout.flush()

                    last_ui = current_str

            except Exception as e:
                # Handle any display errors gracefully
                pass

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
            print("Type 'help' for available commands\n")

            # Start heartbeat monitoring thread
            monitor_thread = threading.Thread(target=self._monitor_heartbeats, daemon=True)
            monitor_thread.start()

            # Start connection acceptance thread
            accept_thread = threading.Thread(target=self._accept_connections, daemon=True)
            accept_thread.start()

            # Start UI update thread
            ui_thread = threading.Thread(target=self._ui_update_loop, daemon=True)
            ui_thread.start()

            # Give UI thread time to start and show initial display
            time.sleep(1.5)

            # Main thread reads commands from stdin
            self._read_commands()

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
