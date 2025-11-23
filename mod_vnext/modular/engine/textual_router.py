"""
Textual Router - Smart routing system with proper TUI

Routes all workflow output through Textual framework for proper sticky header.
Workflow code stays clean - just calls router.write(), router.prompt(), etc.
"""

from textual.app import App, ComposeResult
from textual.containers import Container, Vertical, ScrollableContainer, Horizontal
from textual.widgets import Header, Footer, Static, RichLog, Input, Label, Button
from textual.reactive import reactive
from textual.message import Message
from rich.panel import Panel
from rich.table import Table
from rich.text import Text
from typing import Optional, Callable, Any
import threading
import asyncio
from queue import Queue
import sys


class LogMessage(Static):
    """A log message with a copy button"""

    def __init__(self, message: str, style: str = "", message_id: int = 0):
        super().__init__()
        self.message_text = message
        self.message_style = style
        self.message_id = message_id

    def compose(self) -> ComposeResult:
        """Compose the log message"""
        from rich.text import Text

        # Check if message_text is already a Rich Text object
        if isinstance(self.message_text, Text):
            # Already a Rich Text object, use it directly
            yield Static(self.message_text, classes="log-text", shrink=False)
        elif self.message_style:
            # Apply style to plain text
            styled_text = Text(self.message_text, style=self.message_style)
            yield Static(styled_text, classes="log-text", shrink=False)
        else:
            # Plain text without styling
            yield Static(self.message_text, classes="log-text", markup=False, shrink=False)



class UpdateStatus(Message):
    """Message to update status panel"""
    def __init__(self, status_data: dict):
        super().__init__()
        self.status_data = status_data


class WriteLog(Message):
    """Message to write to output log"""
    def __init__(self, message: str, style: str = ""):
        super().__init__()
        self.message = message
        self.style = style


class UpdateTempStatus(Message):
    """Message to update temporary status line (updates last line in place)"""
    def __init__(self, message: str):
        super().__init__()
        self.message = message


class ClearTempStatus(Message):
    """Message to clear temporary status line"""
    pass


class PromptUser(Message):
    """Message to prompt user for input"""
    def __init__(self, prompt: str, response_event: threading.Event, response_holder: dict):
        super().__init__()
        self.prompt = prompt
        self.response_event = response_event
        self.response_holder = response_holder


class WorkflowDisplay(App):
    """
    Textual app for workflow display with sticky header

    Layout:
    - Top: Status header (sticky)
    - Middle: Scrolling output log
    - Bottom: Footer with help

    """

    CSS = """
    Screen {
        layout: vertical;
    }

    #status_panel {
        height: auto;
        max-height: 50%;
        dock: top;
        overflow-y: auto;
    }

    #temp_status {
        height: auto;
        background: $panel;
        color: $text-muted;
        padding: 0 1;
    }

    #output_log {
        height: 1fr;
        border: solid $primary;
        overflow-x: auto;
    }

    #log_container {
        width: 100%;
        height: auto;
    }

    .log-text {
        width: 100%;
        height: auto;
    }


    .copy-button {
        width: 3;
        height: 1;
        min-width: 3;
        min-height: 1;
        padding: 0;
        margin: 0;
        border: none;
    }

    #input_container {
        height: 5;
        dock: bottom;
        background: $panel;
        padding: 0 1;
    }

    #prompt_label {
        width: auto;
        padding: 1 0;
    }

    #user_input {
        width: 1fr;
    }

    Footer {
        dock: bottom;
    }
    """

    # Reactive status fields
    duration = reactive(None)
    tones = reactive([])
    workflow_theme = reactive(None)  # Renamed to avoid collision with Textual's theme
    brightness = reactive(None)
    visual_style = reactive(None)
    motion_strength = reactive(None)
    aesthetic_title = reactive(None)
    aesthetic_description = reactive(None)
    idea_title = reactive(None)
    idea_visual = reactive(None)
    current_step_name = reactive(None)
    session_tokens = reactive(0)
    session_prompt_tokens = reactive(0)
    session_completion_tokens = reactive(0)
    total_tokens = reactive(0)
    total_prompt_tokens = reactive(0)
    total_completion_tokens = reactive(0)

    def __init__(self, router):
        super().__init__()
        self.router = router
        self.title = "OMS Video Generator"
        self.current_prompt_event = None
        self.current_response_holder = None
        self.temp_status_line_count = 0  # Track number of temp status lines
        self.message_counter = 0  # Counter for message IDs

    def compose(self) -> ComposeResult:
        """Create the layout"""
        yield Static(id="status_panel")
        with ScrollableContainer(id="output_log"):
            yield Vertical(id="log_container")
        yield Static("", id="temp_status")  # Temporary status line for API calls, etc.
        with Horizontal(id="input_container"):
            yield Label("", id="prompt_label")
            yield Input(placeholder="Waiting for input...", id="user_input", disabled=True)
        yield Footer()

    def on_mount(self) -> None:
        """Called when app mounts"""
        self.update_status_panel()
        # Signal that app is ready
        self.router.app_ready.set()


    def watch_duration(self, value) -> None:
        """Called when duration changes"""
        self._schedule_status_update()

    def watch_tones(self, value) -> None:
        """Called when tones changes"""
        self._schedule_status_update()

    def watch_workflow_theme(self, value) -> None:
        """Called when workflow_theme changes"""
        self._schedule_status_update()

    def watch_aesthetic_title(self, value) -> None:
        """Called when aesthetic changes"""
        self._schedule_status_update()

    def watch_idea_title(self, value) -> None:
        """Called when idea changes"""
        self._schedule_status_update()

    def watch_current_step_name(self, value) -> None:
        """Called when current step changes"""
        self._schedule_status_update()

    def watch_session_tokens(self, value) -> None:
        """Called when session tokens change"""
        self._schedule_status_update()

    def watch_total_tokens(self, value) -> None:
        """Called when total tokens change"""
        self._schedule_status_update()

    def _schedule_status_update(self) -> None:
        """Schedule a status panel update (debounced)"""
        # Cancel previous scheduled update if exists
        if hasattr(self, '_status_update_timer'):
            self._status_update_timer.stop()

        # Schedule new update after 100ms (debounce multiple rapid changes)
        self._status_update_timer = self.set_timer(0.1, self.update_status_panel)

    def _schedule_scroll(self) -> None:
        """Schedule auto-scroll to bottom (debounced)"""
        # Cancel previous scheduled scroll if exists
        if hasattr(self, '_scroll_timer'):
            self._scroll_timer.stop()

        # Schedule scroll after 50ms (debounce rapid messages)
        self._scroll_timer = self.set_timer(0.05, self._do_scroll)

    def _do_scroll(self) -> None:
        """Perform the actual scroll"""
        scroll_container = self.query_one("#output_log", ScrollableContainer)
        scroll_container.scroll_end(animate=False)

    def update_status_panel(self) -> None:
        """Update the status panel with current state"""
        table = Table.grid(padding=(0, 1))
        table.add_column(justify="left")

        # Row 1: Duration, Tones, Theme, Brightness, Style, Motion (all in one row, wraps if too long)
        row1_parts = []
        if self.duration:
            row1_parts.append(f"[cyan]Duration:[/cyan] {self.duration}s")
        if self.tones:
            tones_str = ", ".join(self.tones)
            row1_parts.append(f"[cyan]Tones:[/cyan] {tones_str}")
        if self.workflow_theme:
            row1_parts.append(f"[cyan]Theme:[/cyan] {self.workflow_theme}")
        if self.brightness:
            row1_parts.append(f"[cyan]Brightness:[/cyan] {self.brightness}")
        if self.visual_style:
            row1_parts.append(f"[cyan]Style:[/cyan] {self.visual_style}")
        if self.motion_strength:
            row1_parts.append(f"[cyan]Motion:[/cyan] {self.motion_strength}")
        if row1_parts:
            table.add_row(" | ".join(row1_parts))

        # Row 4: Aesthetic (title and description - no truncation, wrap instead)
        if self.aesthetic_title:
            aesthetic_title = str(self.aesthetic_title)
            aesthetic_row = f"[cyan]Aesthetic:[/cyan] {aesthetic_title}"
            if self.aesthetic_description:
                # Word wrap the description at ~100 chars per line with proper indentation
                desc = str(self.aesthetic_description)
                aesthetic_row += f"\n           {desc}"
            table.add_row(aesthetic_row)

        # Row 5: Idea (title and visual description - no truncation, wrap instead)
        if self.idea_title:
            idea_title = str(self.idea_title)
            idea_row = f"[cyan]Idea:[/cyan] {idea_title}"
            if self.idea_visual:
                # Word wrap the visual description at ~100 chars per line with proper indentation
                visual = str(self.idea_visual)
                idea_row += f"\n      {visual}"
            table.add_row(idea_row)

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
            table.add_row(f"[yellow]Current:[/yellow] {self.current_step_name}")

        # If no data, show waiting message
        if not any([
            self.duration,
            self.tones,
            self.aesthetic_title,
            self.idea_title,
            self.current_step_name
        ]):
            table.add_row("[dim]Waiting for workflow data...[/dim]")

        # Build and update panel
        panel = Panel(
            table,
            title="[bold]Workflow Status[/bold]",
            border_style="blue",
            padding=(0, 1)
        )

        status_widget = self.query_one("#status_panel", Static)
        status_widget.update(panel)

    def _truncate(self, text: str, max_len: int) -> str:
        """Truncate text with ellipsis"""
        if not text:
            return ""
        if len(text) <= max_len:
            return text
        return text[:max_len-3] + "..."

    def on_write_log(self, message: WriteLog) -> None:
        """Handle WriteLog message"""
        container = self.query_one("#log_container", Vertical)

        # Create new log message widget with copy button
        log_msg = LogMessage(message.message, message.style, self.message_counter)
        self.message_counter += 1

        # Mount the new message
        container.mount(log_msg)

        # Limit number of messages in memory (keep last 500)
        children = list(container.children)
        if len(children) > 500:
            # Remove oldest messages
            for old_msg in children[:len(children) - 500]:
                old_msg.remove()

        # Schedule auto-scroll (debounced to avoid scrolling on every message)
        self._schedule_scroll()

    def on_update_temp_status(self, message: UpdateTempStatus) -> None:
        """Handle UpdateTempStatus message - updates temp status line in place"""
        temp_status = self.query_one("#temp_status", Static)
        temp_status.update(message.message)

    def on_clear_temp_status(self, message: ClearTempStatus) -> None:
        """Handle ClearTempStatus message"""
        temp_status = self.query_one("#temp_status", Static)
        temp_status.update("")

    def on_update_status(self, message: UpdateStatus) -> None:
        """Handle UpdateStatus message"""
        # Update reactive properties from status data
        data = message.status_data
        self.duration = data.get('duration')
        self.tones = data.get('tones', [])
        self.workflow_theme = data.get('theme')
        self.brightness = data.get('brightness')
        self.visual_style = data.get('visual_style')
        self.motion_strength = data.get('motion_strength')
        self.aesthetic_title = data.get('aesthetic_title')
        self.aesthetic_description = data.get('aesthetic_description')
        self.idea_title = data.get('idea_title')
        self.idea_visual = data.get('idea_visual')
        self.current_step_name = data.get('current_step_name')
        self.session_tokens = data.get('session_tokens', 0)
        self.session_prompt_tokens = data.get('session_prompt_tokens', 0)
        self.session_completion_tokens = data.get('session_completion_tokens', 0)
        self.total_tokens = data.get('total_tokens', 0)
        self.total_prompt_tokens = data.get('total_prompt_tokens', 0)
        self.total_completion_tokens = data.get('total_completion_tokens', 0)

    def on_prompt_user(self, message: PromptUser) -> None:
        """Handle PromptUser message"""
        # Store event and response holder for when user submits
        self.current_prompt_event = message.response_event
        self.current_response_holder = message.response_holder

        # Update prompt label
        prompt_label = self.query_one("#prompt_label", Label)
        prompt_label.update(message.prompt)

        # Enable and focus input
        user_input = self.query_one("#user_input", Input)
        user_input.disabled = False
        user_input.value = ""
        user_input.placeholder = "Type your response and press Enter..."

        # Focus after the update is complete
        self.call_after_refresh(user_input.focus)

    def on_input_submitted(self, event: Input.Submitted) -> None:
        """Handle user input submission"""
        if event.input.id == "user_input":
            # Get the input value
            response = event.value

            # Store response in holder
            if self.current_response_holder is not None:
                self.current_response_holder['response'] = response

            # Signal that response is ready
            if self.current_prompt_event is not None:
                self.current_prompt_event.set()

            # Clear prompt and disable input
            prompt_label = self.query_one("#prompt_label", Label)
            prompt_label.update("")

            user_input = self.query_one("#user_input", Input)
            user_input.disabled = True
            user_input.value = ""
            user_input.placeholder = "Waiting for input..."

            # Clear stored references
            self.current_prompt_event = None
            self.current_response_holder = None


class TextualRouter:
    """
    Router that manages Textual app for workflow display

    Provides clean API for workflow code:
    - router.write() - write to output log
    - router.write_info/debug/warning/error() - styled messages
    - Status updates via StatusDisplay callbacks (auto-synced)
    """

    def __init__(self, status_display=None):
        """
        Initialize textual router

        Args:
            status_display: Optional StatusDisplay instance
        """
        # Get or create status display reference
        if status_display is None:
            from engine.status_display import get_status_display
            self.status_display = get_status_display()
        else:
            self.status_display = status_display

        # Register for status change notifications
        self.status_display.set_on_change(self._on_status_change)

        # Create Textual app
        self.app = WorkflowDisplay(router=self)
        self.enabled = False
        self.lock = threading.Lock()
        self.app_ready = threading.Event()  # Event to signal app is running

    def start(self):
        """Start the Textual app (wait for app to be ready first)"""
        # Wait for app to be running
        self.app_ready.wait(timeout=5.0)

        with self.lock:
            if not self.enabled:
                self.enabled = True
                # Sync initial status to app
                self._sync_status_to_app()

    def stop(self):
        """Stop the router"""
        with self.lock:
            if self.enabled:
                self.enabled = False

    def run(self, workflow_callable: Callable[[], None]):
        """
        Run the Textual app with workflow in background thread

        Args:
            workflow_callable: Function to run in background (the workflow logic)
        """
        # Save original console mode on Windows
        original_mode = None
        if sys.platform == 'win32':
            try:
                import ctypes
                from ctypes import wintypes
                kernel32 = ctypes.windll.kernel32

                # Get stdout handle
                STD_OUTPUT_HANDLE = -11
                handle = kernel32.GetStdHandle(STD_OUTPUT_HANDLE)

                # Get current mode
                original_mode = wintypes.DWORD()
                kernel32.GetConsoleMode(handle, ctypes.byref(original_mode))
            except:
                pass

        try:
            # Start workflow in background thread
            self.workflow_thread = threading.Thread(target=workflow_callable, daemon=True)
            self.workflow_thread.start()

            # Run Textual app in main thread (blocking)
            # Enable mouse for scrolling
            self.app.run(mouse=True)

            # Wait for workflow thread to complete
            self.workflow_thread.join(timeout=1.0)
        finally:
            # Restore original console mode on Windows
            if sys.platform == 'win32' and original_mode is not None:
                try:
                    import ctypes
                    from ctypes import wintypes
                    kernel32 = ctypes.windll.kernel32

                    STD_OUTPUT_HANDLE = -11
                    handle = kernel32.GetStdHandle(STD_OUTPUT_HANDLE)

                    # Restore original mode
                    kernel32.SetConsoleMode(handle, original_mode)
                except:
                    pass

    def _on_status_change(self):
        """Called when StatusDisplay state changes"""
        if self.enabled:
            self._sync_status_to_app()

    def _sync_status_to_app(self):
        """Sync StatusDisplay data to Textual app reactive properties"""
        # Gather status data
        status_data = {
            'duration': self.status_display.duration,
            'tones': self.status_display.tones,
            'theme': self.status_display.theme,
            'brightness': self.status_display.brightness,
            'visual_style': self.status_display.visual_style,
            'motion_strength': self.status_display.motion_strength,
            'aesthetic_title': self.status_display.aesthetic_title,
            'aesthetic_description': self.status_display.aesthetic_description,
            'idea_title': self.status_display.idea_title,
            'idea_visual': self.status_display.idea_visual,
            'current_step_name': self.status_display.current_step_name,
            'session_tokens': self.status_display.session_tokens,
            'session_prompt_tokens': self.status_display.session_prompt_tokens,
            'session_completion_tokens': self.status_display.session_completion_tokens,
            'total_tokens': self.status_display.total_tokens,
            'total_prompt_tokens': self.status_display.total_prompt_tokens,
            'total_completion_tokens': self.status_display.total_completion_tokens,
        }

        # Debug: Log what we're syncing
        import sys
        print(f"[DEBUG] Syncing status: duration={status_data['duration']}, tones={status_data['tones']}, brightness={status_data['brightness']}, visual_style={status_data['visual_style']}, motion_strength={status_data['motion_strength']}", file=sys.stderr, flush=True)

        # Post message to app (thread-safe)
        try:
            self.app.call_from_thread(self.app.post_message, UpdateStatus(status_data))
        except RuntimeError:
            # App not running yet
            pass

    def _ansi_to_rich_text(self, text: str):
        """Convert ANSI codes to Rich Text object"""
        import re
        from rich.text import Text

        # Pattern to match ANSI 24-bit color codes: \033[48;2;R;G;Bm
        ansi_bg_pattern = re.compile(r'\x1B\[48;2;(\d+);(\d+);(\d+)m')
        # Pattern to match reset code
        ansi_reset_pattern = re.compile(r'\x1B\[0m')

        # Split text by ANSI codes
        result = Text()
        pos = 0
        current_bg = None

        for match in re.finditer(r'\x1B\[[^m]+m', text):
            # Add text before this code
            if match.start() > pos:
                chunk = text[pos:match.start()]
                if current_bg:
                    result.append(chunk, style=f"on {current_bg}")
                else:
                    result.append(chunk)

            # Check what type of code this is
            code = match.group(0)
            bg_match = ansi_bg_pattern.match(code)

            if bg_match:
                # Background color code
                r, g, b = bg_match.groups()
                current_bg = f"rgb({r},{g},{b})"
            elif ansi_reset_pattern.match(code):
                # Reset code
                current_bg = None

            pos = match.end()

        # Add remaining text
        if pos < len(text):
            chunk = text[pos:]
            if current_bg:
                result.append(chunk, style=f"on {current_bg}")
            else:
                result.append(chunk)

        return result

    def write(self, message: str, style: str = ""):
        """Write a message to the output log"""
        if not self.enabled:
            return
        # Convert ANSI codes to Rich Text for proper color rendering
        # Check if message contains ANSI codes
        if '\x1B[' in message:
            # Convert to Rich Text object
            rich_text = self._ansi_to_rich_text(message)
            # Post as Rich Text with empty string message (text is in the Rich object)
            self.app.call_from_thread(self.app.post_message, WriteLog(rich_text, style))
        else:
            # Plain text, no conversion needed
            self.app.call_from_thread(self.app.post_message, WriteLog(message, style))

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

    def write_header(self, text: str):
        """Write a section header"""
        self.write_separator("=", 80)
        self.write(text, style="bold cyan")
        self.write_separator("=", 80)

    def write_section(self, text: str):
        """Write a section title"""
        self.write(f"### {text}", style="bold")

    def update_temp_status(self, message: str):
        """Update temporary status line (updates in place)"""
        if not self.enabled:
            return
        try:
            self.app.call_from_thread(self.app.post_message, UpdateTempStatus(message))
        except RuntimeError:
            # App is not running (either not started yet or already stopped)
            pass

    def clear_temp_status(self):
        """Clear temporary status line"""
        if not self.enabled:
            return
        try:
            self.app.call_from_thread(self.app.post_message, ClearTempStatus())
        except RuntimeError:
            # App is not running (either not started yet or already stopped)
            pass

    def prompt(self, message: str, multiline: bool = False) -> str:
        """
        Prompt user for input (blocking call from workflow thread)

        Args:
            message: Prompt message to display
            multiline: Ignored (for compatibility with other routers)

        Returns:
            User's response string
        """
        if not self.enabled:
            # Fallback to standard input if router not enabled
            return input(message)

        # Create event and response holder for thread communication
        response_event = threading.Event()
        response_holder = {}

        # Post prompt message to app
        self.app.call_from_thread(self.app.post_message, PromptUser(message, response_event, response_holder))

        # Wait for user to submit response
        response_event.wait()

        # Return the response
        return response_holder.get('response', '')


# Global instance
_textual_router: Optional[TextualRouter] = None


def get_textual_router() -> TextualRouter:
    """Get or create the global textual router instance"""
    global _textual_router
    if _textual_router is None:
        _textual_router = TextualRouter()
    return _textual_router


def start_textual_router():
    """Start the global textual router"""
    router = get_textual_router()
    router.start()


def stop_textual_router():
    """Stop the global textual router"""
    router = get_textual_router()
    router.stop()
