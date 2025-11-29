"""
Console Router - Simple text-based output for standard terminal mode

Provides the same interface as TextualRouter but outputs to standard console.
No TUI, no fancy panels - just plain text output.
"""

import sys
import threading
from typing import Optional
from prompt_toolkit import prompt as pt_prompt
from prompt_toolkit.key_binding import KeyBindings


class ConsoleRouter:
    """
    Simple console output router for non-TUI mode.

    Provides the same interface as TextualRouter but outputs to stdout/stderr.
    """

    def __init__(self, status_display=None):
        """
        Initialize console router

        Args:
            status_display: Optional StatusDisplay instance (for compatibility)
        """
        # Get or create status display reference (for compatibility)
        if status_display is None:
            from engine.workflow_status import get_status_display
            self.status_display = get_status_display()
        else:
            self.status_display = status_display

        # Don't register for status change notifications in console mode
        # (we don't show a live status panel)

        self.enabled = False
        self.lock = threading.Lock()

    def start(self):
        """Start the router (just enables it)"""
        with self.lock:
            self.enabled = True

    def stop(self):
        """Stop the router"""
        with self.lock:
            self.enabled = False

    def run(self, workflow_callable):
        """
        Run workflow in console mode (no TUI)

        Args:
            workflow_callable: Function to run the workflow
        """
        # Enable the router
        self.start()

        # Just run the workflow directly in the main thread
        try:
            workflow_callable()
        finally:
            self.stop()

    def write(self, message: str, style: str = ""):
        """Write a message to stdout"""
        if not self.enabled:
            # If not enabled yet, still print to stdout for compatibility
            print(message, flush=True)
            return
        print(message, flush=True)

    def write_debug(self, message: str):
        """Write a debug message"""
        # Don't add prefix - logger formatter will add it
        self.write(message)

    def write_info(self, message: str):
        """Write an info message"""
        self.write(message)

    def write_warning(self, message: str):
        """Write a warning message"""
        # Don't add prefix - logger formatter will add it
        self.write(message)

    def write_error(self, message: str):
        """Write an error message"""
        # Don't add prefix - logger formatter will add it
        # Print directly to stderr in console mode
        print(message, file=sys.stderr, flush=True)

    def write_separator(self, char: str = "─", length: int = 80):
        """Write a separator line"""
        self.write(char * length)

    def write_header(self, text: str):
        """Write a section header"""
        self.write_separator("=", 80)
        self.write(text)
        self.write_separator("=", 80)

    def write_section(self, text: str):
        """Write a section title"""
        self.write(f"### {text}")

    def update_temp_status(self, message: str):
        """Update temporary status (just print it in console mode)"""
        if not self.enabled:
            return
        # In console mode, just print with carriage return for updating
        print(f"\r{message}", end='', flush=True)

    def clear_temp_status(self):
        """Clear temporary status"""
        if not self.enabled:
            return
        # Clear the line
        print("\r" + " " * 80 + "\r", end='', flush=True)

    def prompt(self, message: str, multiline: bool = False) -> str:
        """
        Prompt user for input with optional multi-line support

        Args:
            message: Prompt message to display
            multiline: If True, use prompt_toolkit for multi-line input. If False, use regular input()

        Returns:
            User's response string
        """
        if multiline:
            # Use prompt_toolkit for multi-line input
            # Alt+Enter or Esc+Enter for new lines, Enter to submit
            try:
                # Create custom key bindings for multi-line
                bindings = KeyBindings()

                # Show helpful message
                print(message)
                print("(Alt+Enter or Esc+Enter for new line, Enter to submit)")

                result = pt_prompt(
                    "> ",
                    multiline=True,
                    key_bindings=bindings
                )
                return result.strip()
            except (EOFError, KeyboardInterrupt):
                # Handle Ctrl+C or Ctrl+D gracefully
                return ""
        else:
            # Regular single-line input
            return input(message).strip()


# Singleton instance
_console_router_instance: Optional[ConsoleRouter] = None
_console_router_lock = threading.Lock()


def get_console_router() -> ConsoleRouter:
    """Get or create the singleton ConsoleRouter instance"""
    global _console_router_instance

    if _console_router_instance is None:
        with _console_router_lock:
            if _console_router_instance is None:
                _console_router_instance = ConsoleRouter()

    return _console_router_instance
