"""
Prompt Toolkit Router - Proper threading with queue-based communication

Architecture:
- Main thread: Runs prompt_toolkit Application (event loop)
- Background thread: Runs workflow
- Communication: Thread-safe queue for messages
- UI updates: ONLY from main thread via periodic queue processing

This fixes the threading issues from the original implementation.
"""

from prompt_toolkit import Application
from prompt_toolkit.layout import Layout, HSplit, Window, FormattedTextControl, VSplit
from prompt_toolkit.key_binding import KeyBindings
from prompt_toolkit.layout.controls import BufferControl
from prompt_toolkit.buffer import Buffer
from prompt_toolkit.layout.containers import ScrollOffsets
from prompt_toolkit.filters import Condition
import asyncio
import queue
import threading
from typing import Optional


class PromptToolkitRouter:
    """
    Router using prompt_toolkit with proper threading model

    Key Design:
    - All UI updates happen in main thread
    - Workflow thread sends messages via queue
    - Periodic queue processing from event loop
    """

    def __init__(self, status_display):
        self.status_display = status_display
        self.enabled = False
        self.app = None

        # Thread-safe message queue
        self.message_queue = queue.Queue()

        # Buffers (only accessed from main thread)
        # Note: log_buffer is not read_only to allow programmatic inserts,
        # but user editing is prevented via key bindings
        self.log_buffer = Buffer()
        self.input_buffer = Buffer()

        # Window references (set during layout creation)
        self.log_window = None
        self.log_control = None

        # State
        self.status_text = ""
        self.temp_status_text = ""

        # Input handling
        self.input_event = None
        self.input_response = None
        self.waiting_for_input = False

        # Register for status change notifications
        self.status_display.set_on_change(self._on_status_change)

    def enable(self):
        """Enable the router"""
        self.enabled = True

    def disable(self):
        """Disable the router"""
        self.enabled = False
        if self.app and self.app.is_running:
            # Queue exit command
            self.message_queue.put(('exit', None))

    def _on_status_change(self):
        """Called when StatusDisplay state changes - queues UI update"""
        if self.enabled:
            self.message_queue.put(('status_update', None))

    def _update_status_text(self):
        """Update the status panel text from StatusDisplay (main thread only)"""
        lines = []

        # Session info
        if self.status_display.current_step_name:
            lines.append(f"Step: {self.status_display.current_step_name}")

        # Initial selections
        if self.status_display.duration:
            lines.append(f"Duration: {self.status_display.duration}s")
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
                lines.append(f"  {self.status_display.aesthetic_description[:60]}...")

        if self.status_display.idea_title:
            lines.append(f"Idea: {self.status_display.idea_title}")
            if self.status_display.idea_visual:
                lines.append(f"  {self.status_display.idea_visual[:60]}...")

        # Token usage
        if self.status_display.session_tokens > 0:
            lines.append(f"\nSession Tokens: {self.status_display.session_tokens:,}")

        if self.status_display.total_tokens > 0:
            lines.append(f"Total Tokens: {self.status_display.total_tokens:,}")

        self.status_text = "\n".join(lines)

    def _get_status_text(self):
        """Get current status text for display"""
        if self.temp_status_text:
            return self.status_text + "\n\n" + self.temp_status_text
        return self.status_text

    async def _process_message_queue_async(self):
        """Process messages from queue (called periodically from event loop)"""
        try:
            # Process all available messages
            while True:
                msg_type, data = self.message_queue.get_nowait()

                if msg_type == 'log':
                    # Append to log buffer
                    old_len = len(self.log_buffer.text)
                    self.log_buffer.insert_text(data + '\n')
                    # Only auto-scroll if already at bottom (within 50 chars of end)
                    if self.log_buffer.cursor_position >= old_len - 50:
                        self.log_buffer.cursor_position = len(self.log_buffer.text)

                elif msg_type == 'status_update':
                    self._update_status_text()

                elif msg_type == 'temp_status':
                    self.temp_status_text = data

                elif msg_type == 'clear_temp_status':
                    self.temp_status_text = ""

                elif msg_type == 'prompt':
                    # Show prompt in log
                    prompt_text = data
                    self.log_buffer.insert_text(prompt_text)
                    self.log_buffer.cursor_position = len(self.log_buffer.text)

                    # Set input mode
                    self.waiting_for_input = True
                    self.input_buffer.text = ""

                    # Focus input
                    if self.app:
                        self.app.layout.focus(self.input_buffer)

                elif msg_type == 'exit':
                    if self.app:
                        self.app.exit()
                    return

                # Invalidate UI to trigger redraw
                if self.app:
                    self.app.invalidate()

        except queue.Empty:
            # No more messages
            pass

    def _create_layout(self):
        """Create the application layout"""
        # Status window at top
        status_window = Window(
            content=FormattedTextControl(
                text=self._get_status_text,
                focusable=False
            ),
            height=lambda: len(self._get_status_text().split('\n')),
            dont_extend_height=True
        )

        # Separator
        separator = Window(
            height=1,
            char="─",
            dont_extend_height=True
        )

        # Log window (scrollable, fills remaining space)
        self.log_control = BufferControl(
            buffer=self.log_buffer,
            focusable=True
        )
        self.log_window = Window(
            content=self.log_control,
            wrap_lines=True,
            always_hide_cursor=False  # Show cursor for scrolling reference
        )

        # Input prompt indicator
        def get_input_indicator():
            if self.waiting_for_input:
                return ">>> "
            return ""

        input_indicator = Window(
            content=FormattedTextControl(
                text=get_input_indicator,
                focusable=False
            ),
            height=1,
            dont_extend_height=True
        )

        # Input window
        input_window = Window(
            content=BufferControl(
                buffer=self.input_buffer,
                focusable=True
            ),
            height=1,
            dont_extend_height=True
        )

        # Layout: status at top, logs in middle, input at bottom
        return Layout(
            HSplit([
                status_window,
                separator,
                self.log_window,
                input_indicator,
                input_window,
            ]),
            focused_element=self.log_buffer
        )

    def _create_key_bindings(self):
        """Create key bindings"""
        kb = KeyBindings()

        @kb.add('c-c')
        @kb.add('c-q')
        def exit_app(event):
            """Exit on Ctrl+C or Ctrl+Q"""
            event.app.exit()

        @kb.add('enter')
        def handle_enter(event):
            """Handle Enter key for input submission"""
            if self.waiting_for_input and self.input_event:
                # Get input value
                response = self.input_buffer.text

                # Store response
                self.input_response = response

                # Signal response ready
                self.input_event.set()

                # Clear input state
                self.waiting_for_input = False
                self.input_buffer.text = ""

                # Echo input to log
                self.log_buffer.insert_text(response + '\n')
                self.log_buffer.cursor_position = len(self.log_buffer.text)

                # Refocus log
                event.app.layout.focus(self.log_buffer)

        # Scroll bindings for log window
        # In API wait mode (not waiting_for_input): arrow keys and PageUp/PageDown work
        # In input mode (waiting_for_input): Use Alt+letter combinations
        @kb.add('up', filter=Condition(lambda: not self.waiting_for_input))
        def scroll_up_normal(event):
            """Scroll up in log (when not in input mode)"""
            # Move cursor up by finding previous line
            pos = self.log_buffer.cursor_position
            if pos > 0:
                # Find the start of current line
                text_before = self.log_buffer.text[:pos]
                last_newline = text_before.rfind('\n')
                if last_newline > 0:
                    # Find the start of previous line
                    text_before_prev = text_before[:last_newline]
                    prev_newline = text_before_prev.rfind('\n')
                    self.log_buffer.cursor_position = prev_newline + 1 if prev_newline >= 0 else 0
                else:
                    self.log_buffer.cursor_position = 0
            event.app.invalidate()

        @kb.add('down', filter=Condition(lambda: not self.waiting_for_input))
        def scroll_down_normal(event):
            """Scroll down in log (when not in input mode)"""
            # Move cursor down by finding next line
            pos = self.log_buffer.cursor_position
            text = self.log_buffer.text
            if pos < len(text):
                # Find next newline
                next_newline = text.find('\n', pos)
                if next_newline >= 0:
                    self.log_buffer.cursor_position = next_newline + 1
                else:
                    self.log_buffer.cursor_position = len(text)
            event.app.invalidate()

        @kb.add('pageup', filter=Condition(lambda: not self.waiting_for_input))
        def page_up_normal(event):
            """Page up in log (when not in input mode)"""
            # Move up 10 lines
            for _ in range(10):
                pos = self.log_buffer.cursor_position
                if pos > 0:
                    text_before = self.log_buffer.text[:pos]
                    last_newline = text_before.rfind('\n')
                    if last_newline > 0:
                        text_before_prev = text_before[:last_newline]
                        prev_newline = text_before_prev.rfind('\n')
                        self.log_buffer.cursor_position = prev_newline + 1 if prev_newline >= 0 else 0
                    else:
                        self.log_buffer.cursor_position = 0
                        break
            event.app.invalidate()

        @kb.add('pagedown', filter=Condition(lambda: not self.waiting_for_input))
        def page_down_normal(event):
            """Page down in log (when not in input mode)"""
            # Move down 10 lines
            for _ in range(10):
                pos = self.log_buffer.cursor_position
                text = self.log_buffer.text
                if pos < len(text):
                    next_newline = text.find('\n', pos)
                    if next_newline >= 0:
                        self.log_buffer.cursor_position = next_newline + 1
                    else:
                        self.log_buffer.cursor_position = len(text)
                        break
            event.app.invalidate()

        # For input mode, use F-keys for scroll (less likely to conflict)
        # Use eager=True to override default buffer key bindings
        @kb.add('f5', eager=True)  # F5 to scroll up
        def scroll_up_input(event):
            """Scroll up in log (works in input mode)"""
            # Debug: Add marker to log
            old_text = self.log_buffer.text
            self.log_buffer.text = old_text + "[F5 PRESSED]\n"

            current_focus = event.app.layout.current_window
            was_waiting = self.waiting_for_input
            event.app.layout.focus(self.log_buffer)

            # Manual cursor positioning
            pos = self.log_buffer.cursor_position
            if pos > 0:
                text_before = self.log_buffer.text[:pos]
                last_newline = text_before.rfind('\n')
                if last_newline > 0:
                    text_before_prev = text_before[:last_newline]
                    prev_newline = text_before_prev.rfind('\n')
                    self.log_buffer.cursor_position = prev_newline + 1 if prev_newline >= 0 else 0
                else:
                    self.log_buffer.cursor_position = 0

            if was_waiting and current_focus:
                event.app.layout.focus(current_focus)
            event.app.invalidate()

        @kb.add('f6', eager=True)  # F6 to scroll down
        def scroll_down_input(event):
            """Scroll down in log (works in input mode)"""
            current_focus = event.app.layout.current_window
            was_waiting = self.waiting_for_input
            event.app.layout.focus(self.log_buffer)

            # Manual cursor positioning
            pos = self.log_buffer.cursor_position
            text = self.log_buffer.text
            if pos < len(text):
                next_newline = text.find('\n', pos)
                if next_newline >= 0:
                    self.log_buffer.cursor_position = next_newline + 1
                else:
                    self.log_buffer.cursor_position = len(text)

            if was_waiting and current_focus:
                event.app.layout.focus(current_focus)
            event.app.invalidate()

        @kb.add('f7', eager=True)  # F7 for page up
        def page_up_input(event):
            """Page up in log (works in input mode)"""
            current_focus = event.app.layout.current_window
            was_waiting = self.waiting_for_input
            event.app.layout.focus(self.log_buffer)

            # Move up 10 lines
            for _ in range(10):
                pos = self.log_buffer.cursor_position
                if pos > 0:
                    text_before = self.log_buffer.text[:pos]
                    last_newline = text_before.rfind('\n')
                    if last_newline > 0:
                        text_before_prev = text_before[:last_newline]
                        prev_newline = text_before_prev.rfind('\n')
                        self.log_buffer.cursor_position = prev_newline + 1 if prev_newline >= 0 else 0
                    else:
                        self.log_buffer.cursor_position = 0
                        break

            if was_waiting and current_focus:
                event.app.layout.focus(current_focus)
            event.app.invalidate()

        @kb.add('f8', eager=True)  # F8 for page down
        def page_down_input(event):
            """Page down in log (works in input mode)"""
            current_focus = event.app.layout.current_window
            was_waiting = self.waiting_for_input
            event.app.layout.focus(self.log_buffer)

            # Move down 10 lines
            for _ in range(10):
                pos = self.log_buffer.cursor_position
                text = self.log_buffer.text
                if pos < len(text):
                    next_newline = text.find('\n', pos)
                    if next_newline >= 0:
                        self.log_buffer.cursor_position = next_newline + 1
                    else:
                        self.log_buffer.cursor_position = len(text)
                        break

            if was_waiting and current_focus:
                event.app.layout.focus(current_focus)
            event.app.invalidate()

        @kb.add('escape', 'h')  # Alt+H for home
        def go_home(event):
            """Go to start of log"""
            current_focus = event.app.layout.current_window
            was_waiting = self.waiting_for_input
            event.app.layout.focus(self.log_buffer)
            self.log_buffer.cursor_position = 0
            if was_waiting and current_focus:
                event.app.layout.focus(current_focus)
            event.app.invalidate()

        @kb.add('escape', 'e')  # Alt+E for end
        def go_end(event):
            """Go to end of log"""
            current_focus = event.app.layout.current_window
            was_waiting = self.waiting_for_input
            event.app.layout.focus(self.log_buffer)
            self.log_buffer.cursor_position = len(self.log_buffer.text)
            if was_waiting and current_focus:
                event.app.layout.focus(current_focus)
            event.app.invalidate()

        return kb

    def run(self, workflow_callable):
        """
        Run the router (blocking, call from main thread)

        Args:
            workflow_callable: Function that runs the workflow
        """
        # Create application
        layout = self._create_layout()
        key_bindings = self._create_key_bindings()

        self.app = Application(
            layout=layout,
            key_bindings=key_bindings,
            full_screen=True,
            mouse_support=False  # Disable to allow native terminal text selection
        )

        # Start workflow in background thread
        workflow_thread = threading.Thread(target=workflow_callable, daemon=True)
        workflow_thread.start()

        # Run application with background task for queue processing
        async def run_with_queue_processing():
            # Start background task
            async def process_queue_periodically():
                while self.enabled:
                    await self._process_message_queue_async()
                    await asyncio.sleep(0.05)  # Check every 50ms

            task = asyncio.create_task(process_queue_periodically())

            try:
                # Run the application
                await self.app.run_async()
            finally:
                # Cancel background task
                task.cancel()
                try:
                    await task
                except asyncio.CancelledError:
                    pass

        # Run application (blocking)
        try:
            asyncio.run(run_with_queue_processing())
        finally:
            # Signal threads to stop
            self.enabled = False
            # Wait for workflow to finish
            workflow_thread.join(timeout=1.0)

    # ========== Public API (called from workflow thread) ==========

    def write(self, message: str, style: str = ""):
        """Write a message to the log (thread-safe)"""
        if not self.enabled:
            print(message)
            return
        self.message_queue.put(('log', message))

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
        """Update temporary status line (thread-safe)"""
        if not self.enabled:
            return
        self.message_queue.put(('temp_status', message))

    def clear_temp_status(self):
        """Clear temporary status line (thread-safe)"""
        if not self.enabled:
            return
        self.message_queue.put(('clear_temp_status', None))

    def prompt(self, prompt_text: str) -> str:
        """
        Prompt user for input (thread-safe)

        Args:
            prompt_text: The prompt to display

        Returns:
            User's input string, or None if app exited
        """
        if not self.enabled:
            return input(prompt_text)

        # Create event for response
        self.input_event = threading.Event()
        self.input_response = None

        # Queue the prompt message
        self.message_queue.put(('prompt', prompt_text))

        # Wait for response
        while not self.input_event.is_set():
            self.input_event.wait(timeout=0.1)
            # Check if app is still running
            if self.app and not self.app.is_running:
                return None

        # Return the response
        return self.input_response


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
