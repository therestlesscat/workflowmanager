"""
Rich Router - TUI using Rich for rendering and blessed for terminal control
Simple, reliable, with perfect text selection support from the terminal
"""

from rich.console import Console
from rich.panel import Panel
from rich.text import Text
from blessed import Terminal
import threading
import sys
from typing import Optional


class RichRouter:
    """
    Router that uses Rich for beautiful rendering and blessed for terminal control.
    Features:
    - Sticky status panel at top (using blessed positioning)
    - Scrollable log output with natural terminal selection
    - Simple input handling with standard input()
    """

    def __init__(self, status_display):
        self.status_display = status_display
        self.enabled = False
        self.term = Terminal()
        self.console = Console()
        self.status_height = 0  # Will be calculated based on content
        self.running = False

        # Register for status change notifications
        self.status_display.set_on_change(self._on_status_change)

    def enable(self):
        """Enable the rich router"""
        self.enabled = True
        self.running = True

        # Enter fullscreen alternate buffer
        print(self.term.enter_fullscreen, end='', flush=True)
        print(self.term.hide_cursor, end='', flush=True)

        # Clear screen
        print(self.term.clear, end='', flush=True)

        # Draw initial status
        self._draw_status()

    def disable(self):
        """Disable the rich router"""
        self.enabled = False
        self.running = False

        # Exit fullscreen and restore cursor
        print(self.term.exit_fullscreen, end='', flush=True)
        print(self.term.normal_cursor, end='', flush=True)

    def run(self, workflow_callable):
        """Run the workflow (simple passthrough for console-like interface)"""
        self.enable()
        try:
            workflow_callable()
        finally:
            self.disable()

    def _on_status_change(self):
        """Called when StatusDisplay state changes"""
        if self.enabled:
            self._draw_status()

    def _draw_status(self):
        """Draw the status panel at the top"""
        lines = []

        # Session info
        if self.status_display.current_step_name:
            lines.append(f"[bold cyan]Step:[/] {self.status_display.current_step_name}")

        # Initial selections
        if self.status_display.duration:
            lines.append(f"[bold]Duration:[/] {self.status_display.duration}")
        if self.status_display.tones:
            tones_str = ", ".join(self.status_display.tones) if isinstance(self.status_display.tones, list) else str(self.status_display.tones)
            lines.append(f"[bold]Tones:[/] {tones_str}")
        if self.status_display.theme:
            lines.append(f"[bold]Theme:[/] {self.status_display.theme}")
        if self.status_display.brightness:
            lines.append(f"[bold]Brightness:[/] {self.status_display.brightness}")
        if self.status_display.visual_style:
            lines.append(f"[bold]Visual Style:[/] {self.status_display.visual_style}")
        if self.status_display.motion_strength:
            lines.append(f"[bold]Motion:[/] {self.status_display.motion_strength}")

        # Aesthetic and idea
        if self.status_display.aesthetic_title:
            lines.append("")
            lines.append(f"[bold green]Aesthetic:[/] {self.status_display.aesthetic_title}")
            if self.status_display.aesthetic_description:
                lines.append(f"  {self.status_display.aesthetic_description}")

        if self.status_display.idea_title:
            lines.append(f"[bold green]Idea:[/] {self.status_display.idea_title}")
            if self.status_display.idea_visual:
                lines.append(f"  {self.status_display.idea_visual}")

        # Token usage
        if self.status_display.session_tokens > 0:
            lines.append("")
            lines.append(f"[dim]Session Tokens: {self.status_display.session_tokens:,} "
                        f"(prompt: {self.status_display.session_prompt_tokens:,}, "
                        f"completion: {self.status_display.session_completion_tokens:,})[/]")

        if self.status_display.total_tokens > 0:
            lines.append(f"[dim]Total Tokens: {self.status_display.total_tokens:,} "
                        f"(prompt: {self.status_display.total_prompt_tokens:,}, "
                        f"completion: {self.status_display.total_completion_tokens:,})[/]")

        content = "\n".join(lines) if lines else "[dim]Workflow Status[/]"

        # Calculate status height
        self.status_height = len(lines) + 2  # +2 for panel borders

        # Move to top and draw panel
        with self.term.location(0, 0):
            # Create panel with content
            panel = Panel(
                content,
                title="[bold]Workflow Status[/]",
                border_style="blue",
                width=self.term.width
            )

            # Render to string and print
            from io import StringIO
            str_buffer = StringIO()
            temp_console = Console(file=str_buffer, width=self.term.width, legacy_windows=False)
            temp_console.print(panel)
            panel_str = str_buffer.getvalue()

            # Print the panel
            print(panel_str, end='', flush=True)

    def _get_log_start_line(self):
        """Get the line number where logs should start (below status panel)"""
        return self.status_height

    def write(self, message: str, style: str = ""):
        """Write a message to the output log"""
        if not self.enabled:
            return

        # Position cursor below status panel
        log_line = self._get_log_start_line()

        # Just print normally - terminal handles scrolling and selection naturally
        # Use rich console for colored output
        if style:
            self.console.print(f"[{style}]{message}[/]")
        else:
            self.console.print(message)

    def write_debug(self, message: str):
        """Write a debug message"""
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

    def update_temp_status(self, message: str):
        """Update temporary status line (shown in status panel)"""
        # For simplicity, just write to log
        # Could enhance this to show in status panel if needed
        pass

    def clear_temp_status(self):
        """Clear temporary status line"""
        pass

    def prompt(self, prompt_text: str) -> str:
        """Prompt user for input"""
        if not self.enabled:
            return input(prompt_text)

        # Write prompt to output
        self.write(prompt_text)

        # Temporarily exit fullscreen for input
        print(self.term.exit_fullscreen, end='', flush=True)
        print(self.term.normal_cursor, end='', flush=True)

        # Get input using standard input()
        response = input(">>> ")

        # Re-enter fullscreen
        print(self.term.enter_fullscreen, end='', flush=True)
        print(self.term.hide_cursor, end='', flush=True)

        # Redraw status
        self._draw_status()

        return response


# Global instance
_rich_router: Optional['RichRouter'] = None


def get_rich_router(status_display=None) -> 'RichRouter':
    """Get or create the global rich router instance"""
    global _rich_router
    if _rich_router is None:
        if status_display is None:
            from engine.status_display import get_status_display
            status_display = get_status_display()
        _rich_router = RichRouter(status_display)
    return _rich_router
