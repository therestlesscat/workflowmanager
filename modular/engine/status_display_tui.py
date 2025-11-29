"""
Status Display TUI Server - Runs as separate process with sticky header

This process:
- Owns the terminal UI with Rich Live display
- Listens for status updates via socket
- Updates the sticky header in real-time
- Never blocks the main workflow
"""

import socket
import json
import threading
import sys
import os
from rich.live import Live
from rich.panel import Panel
from rich.table import Table
from rich.console import Console
from typing import Optional


class StatusDisplayTUI:
    """TUI server for status display with sticky header"""

    def __init__(self, port: int = 9876):
        self.port = port
        self.console = Console(force_terminal=True, legacy_windows=False)
        self.live: Optional[Live] = None
        self.running = False

        # Status data
        self.workflow_name = "OMS Video Generator"
        self.duration = None
        self.tones = []
        self.theme = None
        self.brightness = None
        self.visual_style = None
        self.motion_strength = None
        self.aesthetic_title = None
        self.aesthetic_description = None
        self.idea_title = None
        self.idea_visual = None
        self.current_step = None
        self.current_step_name = None

        # Token tracking
        self.session_prompt_tokens = 0
        self.session_completion_tokens = 0
        self.session_tokens = 0
        self.total_prompt_tokens = 0
        self.total_completion_tokens = 0
        self.total_tokens = 0

    def _truncate(self, text: str, max_len: int) -> str:
        """Truncate text to max length with ellipsis"""
        if not text:
            return ""
        if len(text) <= max_len:
            return text
        return text[:max_len-3] + "..."

    def _build_panel(self) -> Panel:
        """Build the status panel"""
        table = Table.grid(padding=(0, 1))
        table.add_column(justify="left")

        # Row 1: Duration, Theme
        row1_parts = []
        if self.duration:
            row1_parts.append(f"[cyan]Duration:[/cyan] {self.duration}s")
        if self.theme:
            row1_parts.append(f"[cyan]Theme:[/cyan] {self._truncate(self.theme, 25)}")
        if row1_parts:
            table.add_row(" | ".join(row1_parts))

        # Row 2: Tones
        if self.tones:
            tones_str = ", ".join(self.tones)
            tones_text = f"[cyan]Tones:[/cyan] {self._truncate(tones_str, 70)}"
            table.add_row(tones_text)

        # Row 3: Style Settings
        style_parts = []
        if self.brightness:
            style_parts.append(f"[cyan]Brightness:[/cyan] {self.brightness}")
        if self.visual_style:
            style_parts.append(f"[cyan]Style:[/cyan] {self.visual_style}")
        if self.motion_strength:
            style_parts.append(f"[cyan]Motion:[/cyan] {self.motion_strength}")
        if style_parts:
            table.add_row(" | ".join(style_parts))

        # Row 4: Aesthetic
        if self.aesthetic_title:
            aesthetic_text = f"[cyan]Aesthetic:[/cyan] {self._truncate(self.aesthetic_title, 70)}"
            table.add_row(aesthetic_text)

        # Row 5: Idea
        if self.idea_title:
            idea_text = f"[cyan]Idea:[/cyan] {self._truncate(self.idea_title, 70)}"
            table.add_row(idea_text)

        # Row 6: Token Usage (Session)
        if self.session_tokens > 0:
            session_text = (
                f"[cyan]Session:[/cyan] "
                f"{self.session_prompt_tokens:,} prompt | "
                f"{self.session_completion_tokens:,} completion | "
                f"[bold]{self.session_tokens:,}[/bold] total"
            )
            table.add_row(session_text)

        # Row 7: Token Usage (Total)
        if self.total_tokens > 0 and self.total_tokens != self.session_tokens:
            total_text = (
                f"[cyan]Total:[/cyan] "
                f"{self.total_prompt_tokens:,} prompt | "
                f"{self.total_completion_tokens:,} completion | "
                f"[bold green]{self.total_tokens:,}[/bold green] total"
            )
            table.add_row(total_text)

        # Row 8: Current Step
        if self.current_step_name:
            step_text = f"[yellow]Current:[/yellow] {self.current_step_name}"
            table.add_row(step_text)

        # If no data yet, show waiting message
        if not any([self.duration, self.tones, self.aesthetic_title, self.idea_title, self.current_step_name]):
            table.add_row("[dim]Waiting for workflow data...[/dim]")

        panel = Panel(
            table,
            title=f"[bold]{self.workflow_name}[/bold]",
            border_style="blue",
            padding=(0, 1)
        )

        return panel

    def handle_update(self, data: dict):
        """Process an update message and refresh display"""
        update_type = data.get('type')

        if update_type == 'duration':
            self.duration = data.get('value')
        elif update_type == 'tones':
            self.tones = data.get('value', [])
        elif update_type == 'theme':
            self.theme = data.get('value')
        elif update_type == 'brightness':
            self.brightness = data.get('value')
        elif update_type == 'visual_style':
            self.visual_style = data.get('value')
        elif update_type == 'motion_strength':
            self.motion_strength = data.get('value')
        elif update_type == 'aesthetic':
            self.aesthetic_title = data.get('title')
            self.aesthetic_description = data.get('description')
        elif update_type == 'idea':
            self.idea_title = data.get('title')
            self.idea_visual = data.get('visual')
        elif update_type == 'current_step':
            self.current_step = data.get('step_id')
            self.current_step_name = data.get('step_name')
        elif update_type == 'add_tokens':
            self.session_prompt_tokens += data.get('prompt_tokens', 0)
            self.session_completion_tokens += data.get('completion_tokens', 0)
            self.session_tokens += data.get('total_tokens', 0)
            self.total_prompt_tokens += data.get('prompt_tokens', 0)
            self.total_completion_tokens += data.get('completion_tokens', 0)
            self.total_tokens += data.get('total_tokens', 0)
        elif update_type == 'load_state':
            # Bulk load from state
            state = data.get('state', {})
            self.duration = state.get('duration')
            self.tones = state.get('tones', [])
            self.theme = state.get('theme')
            self.brightness = state.get('brightness')
            self.visual_style = state.get('visual_style')
            self.motion_strength = state.get('motion_strength')
            self.aesthetic_title = state.get('aesthetic_title')
            self.aesthetic_description = state.get('aesthetic_description')
            self.idea_title = state.get('idea_title')
            self.idea_visual = state.get('idea_visual')
            self.total_prompt_tokens = state.get('total_prompt_tokens', 0)
            self.total_completion_tokens = state.get('total_completion_tokens', 0)
            self.total_tokens = state.get('total_tokens', 0)
        elif update_type == 'shutdown':
            self.running = False

        # Update the live display
        if self.live:
            self.live.update(self._build_panel())

    def listen_for_updates(self, sock: socket.socket):
        """Listen for incoming update messages"""
        buffer = ""

        while self.running:
            try:
                sock.settimeout(0.5)  # Allow periodic checks of self.running
                data = sock.recv(4096)

                if not data:
                    continue

                buffer += data.decode('utf-8')

                # Process complete JSON messages (newline-delimited)
                while '\n' in buffer:
                    message, buffer = buffer.split('\n', 1)
                    if message.strip():
                        try:
                            update_data = json.loads(message)
                            self.handle_update(update_data)
                        except json.JSONDecodeError as e:
                            print(f"JSON decode error: {e}", file=sys.stderr)

            except socket.timeout:
                continue
            except Exception as e:
                print(f"Error receiving data: {e}", file=sys.stderr)
                break

    def run(self, ready_file_path: str = None):
        """Start the TUI server"""
        # Create socket server
        server_sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        server_sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)

        try:
            server_sock.bind(('localhost', self.port))
            server_sock.listen(1)

            # Signal readiness (parent process waiting for this)
            if ready_file_path:
                # Write ready signal to file
                with open(ready_file_path, 'w') as f:
                    f.write(f"TUI_READY:{self.port}\n")
            else:
                # Fallback to stdout (for debugging)
                print(f"TUI_READY:{self.port}", flush=True)

            # Wait for client connection
            client_sock, addr = server_sock.accept()

            self.running = True

            # Start Live display
            with Live(self._build_panel(), console=self.console, refresh_per_second=4) as live:
                self.live = live

                # Listen for updates in background thread
                listener_thread = threading.Thread(target=self.listen_for_updates, args=(client_sock,))
                listener_thread.daemon = True
                listener_thread.start()

                # Keep alive until shutdown signal
                listener_thread.join()

        except Exception as e:
            print(f"TUI server error: {e}", file=sys.stderr)
        finally:
            server_sock.close()


if __name__ == '__main__':
    # Force UTF-8 encoding for Windows
    if sys.platform == 'win32':
        import io
        sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')
        sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding='utf-8', errors='replace')

    port = int(sys.argv[1]) if len(sys.argv) > 1 else 9876
    ready_file = sys.argv[2] if len(sys.argv) > 2 else None
    tui = StatusDisplayTUI(port=port)
    tui.run(ready_file_path=ready_file)
