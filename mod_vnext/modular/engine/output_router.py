"""
Output Router - Smart routing system for terminal output

Routes all workflow output with periodic header updates at top of terminal.
Uses terminal escape codes to position header without blocking input.

Workflow code stays clean - just calls router.write(), router.prompt(), etc.
No Rich knowledge required in workflow code.
"""

from rich.console import Console
from rich.panel import Panel
from rich.table import Table
from typing import Optional, Callable
import threading
import time
import sys


class OutputRouter:
    """
    Smart output router with automatic status header synchronization.

    Features:
    - Fixed header showing workflow status (auto-updated from StatusDisplay)
    - Scrolling content pane for logs and output
    - Clean API for workflow code (no Rich knowledge needed)
    - Thread-safe
    """

    def __init__(self, status_display=None):
        """
        Initialize output router

        Args:
            status_display: Optional StatusDisplay instance (will auto-detect if None)
        """
        # Force UTF-8 for Windows
        import sys
        if sys.platform == 'win32':
            import io
            sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')
            sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding='utf-8', errors='replace')

        self.console = Console(force_terminal=True, legacy_windows=False)
        self.lock = threading.Lock()

        # Get or create status display reference
        if status_display is None:
            from engine.status_display import get_status_display
            self.status_display = get_status_display()
        else:
            self.status_display = status_display

        # Register for status change notifications
        self.status_display.set_on_change(self._on_status_change)

        # Display state
        self.enabled = False

    def start(self):
        """Start the router (no Live display - just enables output)"""
        with self.lock:
            if not self.enabled:
                self.enabled = True
                # Don't use Live - it blocks input
                # We'll just print updates when state changes

    def stop(self):
        """Stop the router"""
        with self.lock:
            if self.enabled:
                # Print final header
                self._print_header()
                self.enabled = False

    def pause(self):
        """Pause (no-op without Live)"""
        pass

    def resume(self):
        """Resume (no-op without Live)"""
        pass

    def write(self, message: str, style: str = ""):
        """
        Write a message to the content pane

        Args:
            message: Message to write
            style: Optional Rich style (e.g., "bold", "red", "dim")
        """
        if not self.enabled:
            return

        # Just print directly - no Live display
        if style:
            self.console.print(f"[{style}]{message}[/{style}]")
        else:
            self.console.print(message)

    def write_debug(self, message: str):
        """Write a debug message (dimmed)"""
        self.write(f"DEBUG: {message}", style="dim")

    def write_info(self, message: str):
        """Write an info message"""
        self.write(message)

    def write_warning(self, message: str):
        """Write a warning message"""
        self.write(f"WARNING: {message}", style="yellow")

    def write_error(self, message: str):
        """Write an error message"""
        self.write(f"ERROR: {message}", style="red bold")

    def write_separator(self, char: str = "─", length: int = 80):
        """Write a separator line"""
        self.write(char * length, style="dim")

    def write_header(self, text: str):
        """Write a section header"""
        self.write_separator("=", 80)
        self.write(text, style="bold cyan")
        self.write_separator("=", 80)

    def write_section(self, text: str):
        """Write a section title"""
        self.write(f"### {text}", style="bold")

    def _on_status_change(self):
        """Called when StatusDisplay state changes"""
        # Print header when status changes
        self._print_header()

    def _print_header(self):
        """Print the current header"""
        if not self.enabled:
            return

        # Add some spacing before header for visibility
        self.console.print()
        panel = self._build_header_panel()
        self.console.print(panel)
        self.console.print()

    def _build_header_panel(self) -> Panel:
        """Build header panel from StatusDisplay state"""
        # Don't use lock here - just reading status display data
        # Using lock can cause deadlock when called from status change callback
        table = Table.grid(padding=(0, 1))
        table.add_column(justify="left")

        # Row 1: Duration, Theme
        row1_parts = []
        if self.status_display.duration:
            row1_parts.append(f"[cyan]Duration:[/cyan] {self.status_display.duration}s")
        if self.status_display.theme:
            theme_truncated = self._truncate(self.status_display.theme, 25)
            row1_parts.append(f"[cyan]Theme:[/cyan] {theme_truncated}")
        if row1_parts:
            table.add_row(" | ".join(row1_parts))

        # Row 2: Tones
        if self.status_display.tones:
            tones_str = ", ".join(self.status_display.tones)
            tones_truncated = self._truncate(tones_str, 70)
            table.add_row(f"[cyan]Tones:[/cyan] {tones_truncated}")

        # Row 3: Style Settings
        style_parts = []
        if self.status_display.brightness:
            style_parts.append(f"[cyan]Brightness:[/cyan] {self.status_display.brightness}")
        if self.status_display.visual_style:
            style_parts.append(f"[cyan]Style:[/cyan] {self.status_display.visual_style}")
        if self.status_display.motion_strength:
            style_parts.append(f"[cyan]Motion:[/cyan] {self.status_display.motion_strength}")
        if style_parts:
            table.add_row(" | ".join(style_parts))

        # Row 4: Aesthetic (title and description)
        if self.status_display.aesthetic_title:
            aesthetic_truncated = self._truncate(self.status_display.aesthetic_title, 70)
            aesthetic_row = f"[cyan]Aesthetic:[/cyan] {aesthetic_truncated}"
            if self.status_display.aesthetic_description:
                desc_truncated = self._truncate(self.status_display.aesthetic_description, 70)
                aesthetic_row += f"\n           {desc_truncated}"
            table.add_row(aesthetic_row)

        # Row 5: Idea (title and visual description)
        if self.status_display.idea_title:
            idea_truncated = self._truncate(self.status_display.idea_title, 70)
            idea_row = f"[cyan]Idea:[/cyan] {idea_truncated}"
            if self.status_display.idea_visual:
                visual_truncated = self._truncate(self.status_display.idea_visual, 70)
                idea_row += f"\n      {visual_truncated}"
            table.add_row(idea_row)

        # Row 6: Token Usage (Session)
        if self.status_display.session_tokens > 0:
            session_text = (
                f"[cyan]Session:[/cyan] "
                f"{self.status_display.session_prompt_tokens:,} prompt | "
                f"{self.status_display.session_completion_tokens:,} completion | "
                f"[bold]{self.status_display.session_tokens:,}[/bold] total"
            )
            table.add_row(session_text)

        # Row 7: Token Usage (Total)
        if self.status_display.total_tokens > 0 and self.status_display.total_tokens != self.status_display.session_tokens:
            total_text = (
                f"[cyan]Total:[/cyan] "
                f"{self.status_display.total_prompt_tokens:,} prompt | "
                f"{self.status_display.total_completion_tokens:,} completion | "
                f"[bold green]{self.status_display.total_tokens:,}[/bold green] total"
            )
            table.add_row(total_text)

        # Row 8: Current Step
        if self.status_display.current_step_name:
            table.add_row(f"[yellow]Current:[/yellow] {self.status_display.current_step_name}")

        # If no data, show waiting message
        if not any([
            self.status_display.duration,
            self.status_display.tones,
            self.status_display.aesthetic_title,
            self.status_display.idea_title,
            self.status_display.current_step_name
        ]):
            table.add_row("[dim]Waiting for workflow data...[/dim]")

        # Build and return panel
        panel = Panel(
            table,
            title="[bold]OMS Video Generator[/bold]",
            border_style="blue",
            padding=(0, 1)
        )

        return panel

    def _truncate(self, text: str, max_len: int) -> str:
        """Truncate text with ellipsis"""
        if not text:
            return ""
        if len(text) <= max_len:
            return text
        return text[:max_len-3] + "..."

    def refresh(self):
        """Force refresh - print current header"""
        self._print_header()


# Global instance
_output_router: Optional[OutputRouter] = None


def get_output_router() -> OutputRouter:
    """Get or create the global output router instance"""
    global _output_router
    if _output_router is None:
        _output_router = OutputRouter()
    return _output_router


def start_output_router():
    """Start the global output router"""
    router = get_output_router()
    router.start()


def stop_output_router():
    """Stop the global output router"""
    router = get_output_router()
    router.stop()
