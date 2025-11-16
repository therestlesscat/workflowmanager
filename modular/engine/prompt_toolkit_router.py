"""
Prompt Toolkit Router - Advanced TUI with proper text selection
Uses prompt_toolkit for better mouse interaction and text selection
"""

from prompt_toolkit import Application
from prompt_toolkit.layout import Layout, HSplit, Window, FormattedTextControl, VSplit
from prompt_toolkit.widgets import Frame, TextArea
from prompt_toolkit.key_binding import KeyBindings
from prompt_toolkit.formatted_text import HTML, ANSI, FormattedText
from prompt_toolkit.layout.controls import BufferControl
from prompt_toolkit.buffer import Buffer
from prompt_toolkit.layout.containers import ScrollOffsets
import threading
import re
from typing import Optional


class PromptToolkitRouter:
    """
    Router that uses prompt_toolkit for advanced TUI with proper text selection
    """

    def __init__(self, status_display):
        self.status_display = status_display
        self.enabled = False
        self.app = None
        self.app_thread = None
        self.log_buffer = Buffer()  # Not read-only so we can append logs
        self.log_lines = []  # Store log lines separately for thread-safe appending
        self.status_text = ""
        self.temp_status_text = ""
        self.current_prompt_event = None
        self.current_response_holder = None
        self.input_buffer = Buffer()

        # Register for status change notifications
        self.status_display.set_on_change(self._on_status_change)

    def enable(self):
        """Enable the prompt_toolkit router and start the application"""
        self.enabled = True
        self._start_app()

    def disable(self):
        """Disable the prompt_toolkit router"""
        self.enabled = False
        if self.app:
            self.app.exit()

    def _on_status_change(self):
        """Called when StatusDisplay state changes"""
        if self.enabled:
            self._update_status_text()

    def _update_status_text(self):
        """Update the status panel text from StatusDisplay"""
        lines = []

        # Session info
        if self.status_display.current_step_name:
            lines.append(f"Step: {self.status_display.current_step_name}")

        # Initial selections
        if self.status_display.duration:
            lines.append(f"Duration: {self.status_display.duration}")
        if self.status_display.tones:
            tones_str = ", ".join(self.status_display.tones) if isinstance(self.status_display.tones, list) else str(self.status_display.tones)
            lines.append(f"Tones: {tones_str}")
        if self.status_display.theme:
            lines.append(f"Theme: {self.status_display.theme}")
        if self.status_display.brightness:
            lines.append(f"Brightness: {self.status_display.brightness}")
        if self.status_display.visual_style:
            lines.append(f"Visual Style: {self.status_display.visual_style}")
        if self.status_display.motion_strength:
            lines.append(f"Motion: {self.status_display.motion_strength}")

        # Aesthetic and idea
        if self.status_display.aesthetic_title:
            lines.append(f"\nAesthetic: {self.status_display.aesthetic_title}")
            if self.status_display.aesthetic_description:
                lines.append(f"  {self.status_display.aesthetic_description}")

        if self.status_display.idea_title:
            lines.append(f"Idea: {self.status_display.idea_title}")
            if self.status_display.idea_visual:
                lines.append(f"  {self.status_display.idea_visual}")

        # Token usage
        if self.status_display.session_tokens > 0:
            lines.append(f"\nSession Tokens: {self.status_display.session_tokens:,} "
                        f"(prompt: {self.status_display.session_prompt_tokens:,}, "
                        f"completion: {self.status_display.session_completion_tokens:,})")

        if self.status_display.total_tokens > 0:
            lines.append(f"Total Tokens: {self.status_display.total_tokens:,} "
                        f"(prompt: {self.status_display.total_prompt_tokens:,}, "
                        f"completion: {self.status_display.total_completion_tokens:,})")

        self.status_text = "\n".join(lines) if lines else "Workflow Status"

        # Refresh display
        if self.app:
            self.app.invalidate()

    def _ansi_to_formatted_text(self, text: str):
        """Convert ANSI codes to FormattedText for prompt_toolkit"""
        # prompt_toolkit's ANSI class handles this for us
        return ANSI(text)

    def _create_layout(self):
        """Create the prompt_toolkit layout"""
        # Status panel (top, fixed)
        status_window = Window(
            content=FormattedTextControl(
                text=lambda: self.status_text,
                focusable=False
            ),
            height=lambda: len(self.status_text.split('\n')) if self.status_text else 1,
            dont_extend_height=True
        )

        # Temporary status line
        temp_status_window = Window(
            content=FormattedTextControl(
                text=lambda: self.temp_status_text,
                focusable=False
            ),
            height=1,
            dont_extend_height=True
        )

        # Scrollable log output (middle, scrollable)
        log_window = Window(
            content=BufferControl(
                buffer=self.log_buffer,
                focusable=True,
                focus_on_click=True
            ),
            scroll_offsets=ScrollOffsets(top=0, bottom=0),
            wrap_lines=False  # Don't wrap long lines
        )

        # Input field (bottom, shown only when prompting)
        input_label = Window(
            content=FormattedTextControl(
                text=lambda: self._get_input_label(),
                focusable=False
            ),
            height=1,
            dont_extend_height=True
        )

        input_window = Window(
            content=BufferControl(
                buffer=self.input_buffer,
                focusable=True
            ),
            height=1,
            dont_extend_height=True
        )

        # Layout structure
        return Layout(
            HSplit([
                status_window,
                temp_status_window,
                log_window,
                input_label,
                input_window,
            ])
        )

    def _get_input_label(self):
        """Get the input label text"""
        if self.current_prompt_event:
            return ">>> "
        return ""

    def _create_key_bindings(self):
        """Create key bindings"""
        kb = KeyBindings()

        @kb.add('c-c')
        def exit_app(event):
            """Exit on Ctrl+C"""
            event.app.exit()

        @kb.add('c-q')
        def quit_app(event):
            """Exit on Ctrl+Q"""
            event.app.exit()

        @kb.add('enter')
        def handle_enter(event):
            """Handle Enter key for input submission"""
            if self.current_prompt_event:
                # Get input value
                response = self.input_buffer.text

                # Store response
                if self.current_response_holder is not None:
                    self.current_response_holder['response'] = response

                # Signal response ready
                if self.current_prompt_event is not None:
                    self.current_prompt_event.set()

                # Clear input buffer properly
                self.input_buffer.reset()

                # Clear prompt state
                self.current_prompt_event = None
                self.current_response_holder = None

                # Refocus log window
                event.app.layout.focus(self.log_buffer)

        return kb

    def _start_app(self):
        """Start the prompt_toolkit application (blocking, call in main thread)"""
        layout = self._create_layout()
        key_bindings = self._create_key_bindings()

        self.app = Application(
            layout=layout,
            key_bindings=key_bindings,
            full_screen=True,
            mouse_support=True
        )

    def run(self):
        """Run the application (blocking)"""
        if self.app:
            self.app.run()

    def write(self, message: str, style: str = ""):
        """Write a message to the output log"""
        if not self.enabled:
            return

        # Append to log lines list (thread-safe)
        self.log_lines.append(message)

        # Update buffer text with all lines
        # This is safer than using insert_text from different threads
        try:
            new_text = "\n".join(self.log_lines)
            self.log_buffer.text = new_text
            # Move cursor to end
            self.log_buffer.cursor_position = len(new_text)
        except:
            # If buffer update fails, just continue
            pass

        # Invalidate to refresh (thread-safe)
        if self.app:
            self.app.invalidate()

    def write_debug(self, message: str):
        """Write a debug message"""
        self.write(f"DEBUG: {message}")

    def write_info(self, message: str):
        """Write an info message"""
        self.write(message)

    def write_warning(self, message: str):
        """Write a warning message"""
        self.write(f"WARNING: {message}")

    def write_error(self, message: str):
        """Write an error message"""
        self.write(f"ERROR: {message}")

    def write_separator(self, char: str = "─", length: int = 80):
        """Write a separator line"""
        self.write(char * length)

    def update_temp_status(self, message: str):
        """Update temporary status line (updates in place)"""
        if not self.enabled:
            return
        self.temp_status_text = message
        if self.app:
            self.app.invalidate()

    def clear_temp_status(self):
        """Clear temporary status line"""
        if not self.enabled:
            return
        self.temp_status_text = ""
        if self.app:
            self.app.invalidate()

    def prompt(self, prompt_text: str) -> str:
        """Prompt user for input"""
        if not self.enabled:
            return input(prompt_text)

        # Create event and response holder
        response_event = threading.Event()
        response_holder = {'response': None}

        # Set current prompt state
        self.current_prompt_event = response_event
        self.current_response_holder = response_holder

        # Clear input buffer properly
        self.input_buffer.reset()

        # Write prompt to log
        self.write(prompt_text)

        # Focus the input buffer (app.invalidate is thread-safe)
        if self.app:
            # Focus change - this should be safe to call from any thread
            self.app.layout.focus(self.input_buffer)
            # Invalidate is thread-safe and will trigger a redraw
            self.app.invalidate()

        # Wait for response (with timeout to allow checking if app exited)
        while not response_event.is_set():
            # Wait with timeout so we can check if app is still running
            response_event.wait(timeout=0.1)
            # If app was closed, return None
            if self.app and not self.app.is_running:
                return None

        return response_holder['response']


# Global instance
_prompt_toolkit_router: Optional['PromptToolkitRouter'] = None


def get_prompt_toolkit_router(status_display=None) -> 'PromptToolkitRouter':
    """Get or create the global prompt_toolkit router instance"""
    global _prompt_toolkit_router
    if _prompt_toolkit_router is None:
        if status_display is None:
            from engine.status_display import get_status_display
            status_display = get_status_display()
        _prompt_toolkit_router = PromptToolkitRouter(status_display)
    return _prompt_toolkit_router
