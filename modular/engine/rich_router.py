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
import json
import os
import time
import platform
from typing import Optional, List, Tuple
from collections import deque

# Windows-specific for non-blocking keyboard input
if platform.system() == 'Windows':
    import msvcrt


class RichRouter:
    """
    Router that uses Rich for beautiful rendering and blessed for terminal control.
    Features:
    - Sticky status panel at top (using blessed positioning)
    - Scrollable log output with natural terminal selection
    - Simple input handling with standard input()
    """

    def __init__(self, status_display):
        # Force UTF-8 for Windows (needed for Rich tables/Unicode)
        if sys.platform == 'win32':
            import io
            # Only wrap if not already wrapped (avoid double-wrapping)
            if not isinstance(sys.stdout, io.TextIOWrapper) or sys.stdout.encoding != 'utf-8':
                try:
                    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace', line_buffering=True)
                except AttributeError:
                    # stdout might not have .buffer (already wrapped or redirected)
                    pass
            if not isinstance(sys.stderr, io.TextIOWrapper) or sys.stderr.encoding != 'utf-8':
                try:
                    sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding='utf-8', errors='replace', line_buffering=True)
                except AttributeError:
                    # stderr might not have .buffer
                    pass

        self.status_display = status_display
        self.enabled = False
        self.term = Terminal()
        # Create console with proper settings for alternate buffer mode
        # force_terminal ensures ANSI codes are used
        # legacy_windows=False uses modern Windows terminal features
        # color_system='truecolor' enables 24-bit color (for color swatches)
        self.console = Console(
            force_terminal=True,
            legacy_windows=False,
            color_system='truecolor',
            force_interactive=False
        )
        self.status_height = 0  # Dynamic height based on content
        self.running = False
        self.last_status_lines = 0
        self.current_log_line = 0  # Track current position in log area
        self.temp_status_message = ""  # Current temp status message
        self.temp_status_line = 0  # Line number where temp status is displayed

        # Load configuration
        self.config = self._load_config()

        # Scrollback buffer
        self.scrollback_buffer: deque = deque(maxlen=self.config['max_scrollback_lines'])
        self.scroll_offset = 0  # How many lines scrolled back from bottom (0 = at bottom)
        self.last_scroll_time = 0  # Track for fast scroll detection

        # Keyboard input thread
        self.input_thread = None
        self.stop_input_thread = False
        self.in_input_mode = False  # Track if we're waiting for user input
        self.was_in_input_mode = False  # Track if we exited input mode to scroll

        # Key buffer for passing keys from background thread to input handler
        self.input_key_buffer = []
        self.input_key_lock = threading.Lock()

        # Register for status change notifications
        self.status_display.set_on_change(self._on_status_change)

    def _load_config(self):
        """Load configuration from config.json"""
        config_path = os.path.join(os.path.dirname(os.path.dirname(__file__)), 'config.json')
        default_config = {
            'lines_per_page': 'half_screen',
            'lines_per_arrow': 1,
            'fast_scroll_threshold_ms': 200,
            'max_scrollback_lines': 10000
        }

        try:
            if os.path.exists(config_path):
                with open(config_path, 'r') as f:
                    full_config = json.load(f)
                    return {**default_config, **full_config.get('rich_router', {}).get('scroll', {})}
        except Exception:
            pass

        return default_config

    def enable(self):
        """Enable the rich router"""
        # First set enabled to True so _draw_status works
        self.enabled = True
        self.running = True

        # Monkey-patch input() to use our custom handler
        # This allows modules using input() to work with scrollback
        import builtins
        self._original_input = builtins.input
        builtins.input = self._patched_input

        # Enter fullscreen mode with alternate buffer
        print(self.term.enter_fullscreen, end='', flush=True)
        print(self.term.clear, end='', flush=True)

        # Draw initial status at top (this calculates status_height)
        # This will pick up any status data that was loaded before enable() was called
        self._draw_status_initial()

        # Set scrolling region: status panel + temp status line are fixed,
        # log area scrolls (lines after temp_status_line to bottom)
        # ANSI escape code: CSI <top>;<bottom> r
        # Note: lines are 1-indexed in ANSI, 0-indexed in blessed
        if self.status_height > 0:
            # Scrolling region starts after status panel + 1 line for temp status
            print(f'\033[{self.status_height + 2};{self.term.height}r', end='', flush=True)

        # Initialize log position to just below status panel
        # Reserve one line for temp status right after status panel
        self.temp_status_line = self.status_height + 1
        self.current_log_line = self.status_height + 2  # Logs start after temp status line

        # Hide cursor to prevent blinking (will show when prompting for input)
        print('\033[?25l', end='', flush=True)

        # Start keyboard input thread for scroll controls
        self.stop_input_thread = False
        self.input_thread = threading.Thread(target=self._keyboard_input_loop, daemon=True)
        self.input_thread.start()

    def disable(self):
        """Disable the rich router"""
        self.enabled = False
        self.running = False

        # Restore original input() function
        import builtins
        if hasattr(self, '_original_input'):
            builtins.input = self._original_input

        # Stop keyboard input thread
        self.stop_input_thread = True
        if self.input_thread and self.input_thread.is_alive():
            self.input_thread.join(timeout=0.5)

        # Show cursor before exiting
        print('\033[?25h', end='', flush=True)

        # Reset scrolling region to full screen before exiting
        print('\033[r', end='', flush=True)

        # Exit fullscreen and restore normal terminal
        print(self.term.exit_fullscreen, end='', flush=True)

    def run(self, workflow_callable):
        """Run the workflow (simple passthrough for console-like interface)"""
        self.enable()
        try:
            workflow_callable()
        finally:
            self.disable()

    def _on_status_change(self):
        """Called when StatusDisplay state changes"""
        # Always redraw status when it changes, whether enabled or not
        # If not enabled, this is a no-op. If enabled, updates the panel.
        self._draw_status()

    def _draw_status_initial(self):
        """Draw status panel for the first time (called during enable)"""
        # Build panel content (dynamic lines based on available data)
        lines = self._build_status_lines()
        content = "\n".join(lines)

        # Create panel with dynamic height
        from io import StringIO
        str_buffer = StringIO()
        temp_console = Console(file=str_buffer, width=self.term.width, legacy_windows=False)
        panel = Panel(
            content,
            title="[bold]Workflow Status[/]",
            border_style="blue"
        )
        temp_console.print(panel)
        panel_str = str_buffer.getvalue()

        # Calculate actual height
        self.status_height = len(panel_str.rstrip('\n').split('\n'))
        self.last_status_lines = self.status_height

        # Print at top (no scrolling region set yet)
        print('\033[1;1H', end='', flush=True)
        print(panel_str, end='', flush=True)

    def _build_status_lines(self):
        """Build the status panel content lines (matches Textual structure)"""
        lines = []

        # Row 1: Duration, Tones, Theme, Brightness, Style, Motion (all in one row, wraps if needed)
        row1_parts = []
        if self.status_display.duration:
            row1_parts.append(f"[cyan]Duration:[/cyan] {self.status_display.duration}s")
        if self.status_display.tones:
            tones_str = ", ".join(self.status_display.tones) if isinstance(self.status_display.tones, list) else str(self.status_display.tones)
            row1_parts.append(f"[cyan]Tones:[/cyan] {tones_str}")
        if self.status_display.theme:
            row1_parts.append(f"[cyan]Theme:[/cyan] {self.status_display.theme}")
        if self.status_display.brightness:
            row1_parts.append(f"[cyan]Brightness:[/cyan] {self.status_display.brightness}")
        if self.status_display.visual_style:
            row1_parts.append(f"[cyan]Style:[/cyan] {self.status_display.visual_style}")
        if self.status_display.motion_strength:
            row1_parts.append(f"[cyan]Motion:[/cyan] {self.status_display.motion_strength}")
        if row1_parts:
            lines.append(" | ".join(row1_parts))

        # Row 2: Aesthetic (title and description - no truncation, wrap instead)
        if self.status_display.aesthetic_title:
            aesthetic_title = str(self.status_display.aesthetic_title)
            aesthetic_row = f"[cyan]Aesthetic:[/cyan] {aesthetic_title}"
            if self.status_display.aesthetic_description:
                desc = str(self.status_display.aesthetic_description)
                aesthetic_row += f"\n           {desc}"
            lines.append(aesthetic_row)

        # Row 3: Idea (title and visual description - no truncation, wrap instead)
        if self.status_display.idea_title:
            idea_title = str(self.status_display.idea_title)
            idea_row = f"[cyan]Idea:[/cyan] {idea_title}"
            if self.status_display.idea_visual:
                visual = str(self.status_display.idea_visual)
                idea_row += f"\n      {visual}"
            lines.append(idea_row)

        # Row 4: Token Usage (Session)
        if self.status_display.session_tokens > 0:
            session_text = (
                f"[cyan]Session:[/cyan] "
                f"{self.status_display.session_prompt_tokens:,} prompt | "
                f"{self.status_display.session_completion_tokens:,} completion | "
                f"[bold]{self.status_display.session_tokens:,}[/bold] total"
            )
            lines.append(session_text)

        # Row 5: Token Usage (Total)
        if self.status_display.total_tokens > 0 and self.status_display.total_tokens != self.status_display.session_tokens:
            total_text = (
                f"[cyan]Total:[/cyan] "
                f"{self.status_display.total_prompt_tokens:,} prompt | "
                f"{self.status_display.total_completion_tokens:,} completion | "
                f"[bold green]{self.status_display.total_tokens:,}[/bold green] total"
            )
            lines.append(total_text)

        # Row 6: Current Step
        if self.status_display.current_step_name:
            lines.append(f"[yellow]Current:[/yellow] {self.status_display.current_step_name}")

        # If no data, show waiting message
        if not lines:
            lines.append("[dim]Waiting for workflow data...[/dim]")

        return lines

    def _draw_status(self):
        """Draw the status panel at top of screen"""
        # Only draw if router is enabled
        if not self.enabled:
            return

        # Build panel content (dynamic lines)
        lines = self._build_status_lines()
        content = "\n".join(lines)

        # Create panel with dynamic height
        from io import StringIO
        str_buffer = StringIO()
        temp_console = Console(file=str_buffer, width=self.term.width, legacy_windows=False)
        panel = Panel(
            content,
            title="[bold]Workflow Status[/]",
            border_style="blue"
        )
        temp_console.print(panel)
        panel_str = str_buffer.getvalue()

        # Calculate new height
        old_status_height = self.status_height
        new_status_height = len(panel_str.rstrip('\n').split('\n'))
        self.status_height = new_status_height
        self.last_status_lines = new_status_height

        # Save cursor position
        print('\033[s', end='', flush=True)

        # Temporarily disable scrolling region to update status panel
        print('\033[r', end='', flush=True)  # Reset scrolling region

        # Clear the status area (use max of old and new height)
        for i in range(max(old_status_height, new_status_height)):
            print(f'\033[{i+1};1H\033[K', end='', flush=True)

        # Print new status panel at top
        print('\033[1;1H', end='', flush=True)
        print(panel_str, end='', flush=True)

        # Update temp status line position if status height changed
        self.temp_status_line = self.status_height + 1

        # Re-enable scrolling region with new height (after status + temp status line)
        if self.status_height > 0:
            print(f'\033[{self.status_height + 2};{self.term.height}r', end='', flush=True)

    def _get_log_start_line(self):
        """Get the line number where logs should start (below status panel)"""
        return self.status_height

    def write(self, message: str, style: str = ""):
        """Write a message to the output log"""
        if not self.enabled:
            return

        # Add to scrollback buffer
        self.scrollback_buffer.append((message, style))

        # If we're scrolled back, don't display new messages (stay in history)
        if self.scroll_offset > 0:
            return

        # Position cursor in log area and print
        # Terminal will scroll the log region while keeping status panel fixed at top
        if self.current_log_line < self.status_height + 2:
            self.current_log_line = self.status_height + 2

        # Move to the log area (below status panel + temp status line)
        print(self.term.move(self.current_log_line, 0), end='', flush=True)

        # Print the message
        # If message contains ANSI codes, print directly to preserve them
        # Rich console would escape them as literal text
        if '\033[' in message or '\x1b[' in message:
            # Has ANSI codes - print directly
            if style:
                # Apply Rich style wrapper first, then print
                self.console.print(f"[{style}]{message}[/]")
            else:
                # Print directly to preserve ANSI codes
                print(message, flush=True)
        else:
            # No ANSI codes - use Rich console for proper formatting
            if style:
                self.console.print(f"[{style}]{message}[/]")
            else:
                self.console.print(message)

        # Track how many lines this message took (accounting for wrapping)
        visual_lines = self._calculate_visual_lines(message)
        self.current_log_line += visual_lines

        # If we're approaching bottom of screen, let terminal scroll naturally
        if self.current_log_line >= self.term.height - 1:
            # Don't reset position - let it scroll
            pass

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
        """Update temporary status line (displayed below status panel)"""
        if not self.enabled:
            return

        self.temp_status_message = message

        # Position cursor at the temp status line, clear it, and print message in one go
        # Use direct ANSI: move to line, clear line, print dim+italic text
        output = f'\033[{self.temp_status_line};1H\033[K'
        if message:
            output += f"\033[2m\033[3m{message}\033[0m"

        print(output, end='', flush=True)

    def clear_temp_status(self):
        """Clear temporary status line"""
        if not self.enabled:
            return

        self.temp_status_message = ""

        # Position cursor at the temp status line
        print(f'\033[{self.temp_status_line};1H', end='', flush=True)
        # Clear the line
        print('\033[K', end='', flush=True)

    def _patched_input(self, prompt_text: str = "") -> str:
        """Patched input() function that uses our custom handler"""
        # If prompt_text is provided, write it first
        if prompt_text:
            self.write(prompt_text)

        # Enter input mode
        self.in_input_mode = True
        self.was_in_input_mode = False

        # Show cursor
        print('\033[?25h', end='', flush=True)
        sys.stdout.flush()

        # Use our custom input handler on Windows, standard input otherwise
        if platform.system() == 'Windows':
            response = self._windows_input_with_scroll()
        else:
            response = self._original_input("")  # Empty prompt since we already wrote it

        # Hide cursor
        print('\033[?25l', end='', flush=True)

        # Exit input mode
        self.in_input_mode = False
        self.was_in_input_mode = False

        return response

    def prompt(self, prompt_text: str, multiline: bool = False) -> str:
        """Prompt user for input"""
        if not self.enabled:
            return input(prompt_text)

        # Write prompt to output
        self.write(prompt_text)

        # Enter input mode - arrow keys won't scroll, only Page Up/Down
        self.in_input_mode = True
        self.was_in_input_mode = False  # Reset flag

        # Make absolutely sure cursor is visible for input
        # Force show cursor multiple times to override any previous hide commands
        print('\033[?25h', end='', flush=True)
        sys.stdout.flush()

        # Print the input prompt indicator
        print(">>> ", end='', flush=True)

        # On Windows, use custom input handler that allows scrolling
        if platform.system() == 'Windows':
            response = self._windows_input_with_scroll()
        else:
            # On non-Windows, use standard input
            response = input("")  # Empty since we already printed >>>

        # Hide cursor again after input
        print('\033[?25l', end='', flush=True)

        # Exit input mode
        self.in_input_mode = False
        self.was_in_input_mode = False  # Clear flag on normal exit

        return response

    def _windows_input_with_scroll(self) -> str:
        """Windows-specific input handler that allows scrolling with Page Up/Down"""
        # Don't print ">>> " - the prompt was already written via write() or included in input()

        input_buffer = []

        while True:
            # Check if background thread put a key in our buffer
            key = None
            with self.input_key_lock:
                if self.input_key_buffer:
                    key = self.input_key_buffer.pop(0)

            if key:
                # Process the key from background thread
                if key == b'\r':  # Enter
                    print()  # New line
                    return ''.join(input_buffer)
                elif key == b'\x08':  # Backspace
                    if input_buffer:
                        input_buffer.pop()
                        # Erase character on screen
                        print('\b \b', end='', flush=True)
                elif key == b'\x03':  # Ctrl+C
                    print()
                    raise KeyboardInterrupt()
                else:
                    # Regular character
                    try:
                        if isinstance(key, bytes):
                            char = key.decode('utf-8')
                        else:
                            char = key
                        input_buffer.append(char)
                        print(char, end='', flush=True)
                    except:
                        pass
            else:
                # No key available, sleep briefly
                time.sleep(0.01)

    def _keyboard_input_loop(self):
        """Background thread to handle keyboard input for scrolling"""
        if platform.system() != 'Windows':
            # On non-Windows, use blessed's cbreak mode
            with self.term.cbreak():
                while not self.stop_input_thread and self.enabled:
                    key = self.term.inkey(timeout=0.1)
                    if key:
                        self._handle_key(key)
        else:
            # On Windows, use msvcrt which doesn't block stdin
            # Background thread is the ONLY reader - it either handles scroll keys or passes to input handler
            while not self.stop_input_thread and self.enabled:
                try:
                    if msvcrt.kbhit():
                        # Read the key
                        key_bytes = msvcrt.getch()

                        # Handle special keys (arrows, page up/down, etc.)
                        # Special keys in Windows return two bytes: 0x00 or 0xe0 followed by scan code
                        if key_bytes in (b'\x00', b'\xe0'):
                            # Read the second byte (scan code)
                            scan_code = msvcrt.getch()

                            if self.in_input_mode:
                                # In input mode - only handle Page Up/Home to exit input mode
                                if scan_code in (b'I', b'G'):  # Page Up or Home
                                    self._handle_windows_special_key(scan_code)
                                # Ignore other special keys in input mode (arrows don't work in input mode)
                            else:
                                # Not in input mode - handle all scroll keys
                                self._handle_windows_special_key(scan_code)
                        else:
                            # Regular key (not a special key)
                            if self.in_input_mode:
                                # Pass to input handler
                                with self.input_key_lock:
                                    self.input_key_buffer.append(key_bytes)
                            # else: ignore regular keys when not in input mode
                    else:
                        # No key available, sleep very briefly
                        time.sleep(0.005)
                except Exception:
                    # Ignore errors and continue
                    time.sleep(0.005)

    def _handle_windows_special_key(self, scan_code):
        """Handle Windows special keys (msvcrt scan codes)"""
        # Windows scan codes for special keys
        # Reference: https://docs.microsoft.com/en-us/windows/console/console-virtual-terminal-sequences
        current_time = time.time() * 1000  # Convert to milliseconds

        if scan_code == b'I':  # Page Up
            # Page Up always works, even in input mode
            # Exit input mode when first pressed and remember we were in it
            if self.in_input_mode:
                self.was_in_input_mode = True
                self.in_input_mode = False
            self._scroll_up()
        elif scan_code == b'Q':  # Page Down
            # Page Down always works
            # Check if this is a fast page down (holding key)
            if current_time - self.last_scroll_time < self.config['fast_scroll_threshold_ms']:
                self._jump_to_bottom()
            else:
                self._scroll_down()
            self.last_scroll_time = current_time
        elif scan_code == b'H':  # Arrow Up
            # Arrow keys only work when NOT in input mode
            if not self.in_input_mode:
                self._scroll_up(self.config['lines_per_arrow'])
        elif scan_code == b'P':  # Arrow Down
            # Arrow keys only work when NOT in input mode
            if not self.in_input_mode:
                self._scroll_down(self.config['lines_per_arrow'])
        elif scan_code == b'G':  # Home
            # Home always works
            if self.in_input_mode:
                self.was_in_input_mode = True
                self.in_input_mode = False
            self._jump_to_top()
        elif scan_code == b'O':  # End
            # End always works
            self._jump_to_bottom()

    def _handle_key(self, key):
        """Handle keyboard input for scroll navigation (blessed keys for non-Windows)"""
        # Only handle scroll keys, ignore everything else
        if key.name not in ('KEY_PPAGE', 'KEY_NPAGE', 'KEY_UP', 'KEY_DOWN', 'KEY_HOME', 'KEY_END'):
            return

        current_time = time.time() * 1000  # Convert to milliseconds

        if key.name == 'KEY_PPAGE':  # Page Up
            # Page Up always works, even in input mode
            if self.in_input_mode:
                self.was_in_input_mode = True
                self.in_input_mode = False
            self._scroll_up()
        elif key.name == 'KEY_NPAGE':  # Page Down
            # Page Down always works
            # Check if this is a fast page down (holding key)
            if current_time - self.last_scroll_time < self.config['fast_scroll_threshold_ms']:
                self._jump_to_bottom()
            else:
                self._scroll_down()
            self.last_scroll_time = current_time
        elif key.name == 'KEY_UP':  # Arrow Up
            # Arrow keys only work when NOT in input mode
            if not self.in_input_mode:
                self._scroll_up(self.config['lines_per_arrow'])
        elif key.name == 'KEY_DOWN':  # Arrow Down
            # Arrow keys only work when NOT in input mode
            if not self.in_input_mode:
                self._scroll_down(self.config['lines_per_arrow'])
        elif key.name == 'KEY_HOME':  # Home
            # Home always works
            if self.in_input_mode:
                self.was_in_input_mode = True
                self.in_input_mode = False
            self._jump_to_top()
        elif key.name == 'KEY_END':  # End
            # End always works
            self._jump_to_bottom()

    def _get_scroll_amount(self):
        """Calculate how many lines to scroll based on config"""
        if self.config['lines_per_page'] == 'half_screen':
            # Calculate half the visible log area
            log_area_height = self.term.height - self.status_height - 2  # minus status and temp line
            return max(1, log_area_height // 2)
        else:
            return int(self.config['lines_per_page'])

    def _calculate_visual_lines(self, message: str) -> int:
        """Calculate how many visual lines a message will take, accounting for wrapping"""
        import re

        # Strip ANSI codes to get actual text length
        ansi_escape = re.compile(r'\x1B(?:[@-Z\\-_]|\[[0-?]*[ -/]*[@-~])')

        # Split by newlines first
        lines = message.split('\n')
        total_visual_lines = 0

        terminal_width = self.term.width

        for line in lines:
            # Remove ANSI codes to measure actual text
            clean_line = ansi_escape.sub('', line)
            line_length = len(clean_line)

            if line_length == 0:
                # Empty line still takes 1 visual line
                total_visual_lines += 1
            else:
                # Calculate how many lines this will wrap to
                visual_lines = (line_length + terminal_width - 1) // terminal_width
                total_visual_lines += visual_lines

        return max(1, total_visual_lines)

    def _scroll_up(self, lines=None):
        """Scroll up in the buffer by visual screen lines"""
        if lines is None:
            lines = self._get_scroll_amount()

        buffer_size = len(self.scrollback_buffer)
        if buffer_size == 0:
            return

        # Scroll by visual screen lines, not message count
        # Start from current position and move backwards counting visual lines
        current_pos = buffer_size - self.scroll_offset - 1  # Current top message
        lines_scrolled = 0
        messages_to_scroll = 0

        # Move backwards, counting visual lines
        while current_pos - messages_to_scroll >= 0 and lines_scrolled < lines:
            idx = current_pos - messages_to_scroll
            message, _ = self.scrollback_buffer[idx]
            visual_lines = self._calculate_visual_lines(message)

            lines_scrolled += visual_lines
            messages_to_scroll += 1

        # Increase scroll offset by the number of messages
        old_offset = self.scroll_offset
        self.scroll_offset = min(self.scroll_offset + messages_to_scroll, buffer_size - 1)

        # Only redraw if we actually scrolled
        if self.scroll_offset != old_offset:
            self._redraw_buffer()

    def _scroll_down(self, lines=None):
        """Scroll down in the buffer by visual screen lines"""
        if lines is None:
            lines = self._get_scroll_amount()

        if self.scroll_offset == 0:
            return  # Already at bottom

        # Scroll by visual screen lines, not message count
        # Start from current position and move forward counting visual lines
        buffer_size = len(self.scrollback_buffer)
        current_pos = buffer_size - self.scroll_offset  # Current bottom message (exclusive)
        lines_scrolled = 0
        messages_to_scroll = 0

        # Move forward, counting visual lines
        while messages_to_scroll < self.scroll_offset and lines_scrolled < lines:
            idx = current_pos + messages_to_scroll
            if idx >= buffer_size:
                break
            message, _ = self.scrollback_buffer[idx]
            visual_lines = self._calculate_visual_lines(message)

            lines_scrolled += visual_lines
            messages_to_scroll += 1

        # Decrease scroll offset (scroll forward toward present)
        old_offset = self.scroll_offset
        self.scroll_offset = max(0, self.scroll_offset - messages_to_scroll)

        # If we just reached bottom and we were originally in input mode, restore it
        if old_offset > 0 and self.scroll_offset == 0 and self.was_in_input_mode:
            self.in_input_mode = True
            self.was_in_input_mode = False

        # Redraw - this will show any messages that accumulated while scrolled back
        self._redraw_buffer()

        # If we just reached bottom (offset = 0), resume live updates
        if self.scroll_offset == 0:
            # Clear the scroll indicator from temp status line
            print(f'\033[{self.temp_status_line};1H\033[K', end='', flush=True)

            # Find the last line that has content from redraw
            # Calculate where the last message ended
            buffer_size = len(self.scrollback_buffer)
            log_area_height = self.term.height - self.status_height - 2
            start_index = max(0, buffer_size - log_area_height)

            # Count how many screen lines were used
            current_line = self.status_height + 2
            for i in range(start_index, buffer_size):
                message, _ = self.scrollback_buffer[i]
                visual_lines = self._calculate_visual_lines(message)
                current_line += visual_lines

            # Set current_log_line to continue from where redraw ended
            # If it's beyond screen, that's OK - terminal will scroll in the scrolling region
            self.current_log_line = current_line

    def _jump_to_top(self):
        """Jump to the top of the scrollback buffer"""
        buffer_size = len(self.scrollback_buffer)
        if buffer_size > 0:
            # Calculate max offset same way as _scroll_up
            log_area_height = self.term.height - self.status_height - 2
            max_offset = max(0, buffer_size - log_area_height)
            self.scroll_offset = max_offset
            self._redraw_buffer()

    def _jump_to_bottom(self):
        """Jump to the bottom (current/live view)"""
        if self.scroll_offset > 0:
            old_offset = self.scroll_offset
            self.scroll_offset = 0

            # If we were in input mode before scrolling, restore it
            if old_offset > 0 and self.was_in_input_mode:
                self.in_input_mode = True
                self.was_in_input_mode = False

            # Redraw to show all messages that accumulated
            self._redraw_buffer()

            # Clear the scroll indicator from temp status line
            print(f'\033[{self.temp_status_line};1H\033[K', end='', flush=True)

            # Calculate where the last message ended
            buffer_size = len(self.scrollback_buffer)
            log_area_height = self.term.height - self.status_height - 2
            start_index = max(0, buffer_size - log_area_height)

            # Count how many screen lines were used
            current_line = self.status_height + 2
            for i in range(start_index, buffer_size):
                message, _ = self.scrollback_buffer[i]
                visual_lines = self._calculate_visual_lines(message)
                current_line += visual_lines

            # Set current_log_line to continue from where redraw ended
            # If it's beyond screen, that's OK - terminal will scroll in the scrolling region
            self.current_log_line = current_line

    def _redraw_buffer(self):
        """Redraw the log area with content from scrollback buffer"""
        buffer_size = len(self.scrollback_buffer)

        # Calculate log area dimensions
        log_area_height = self.term.height - self.status_height - 2
        log_start_line = self.status_height + 2

        # Always clear the entire log area first
        for i in range(log_area_height):
            line_num = log_start_line + i
            print(f'\033[{line_num};1H\033[K', end='', flush=True)

        if buffer_size == 0:
            return

        # Calculate which messages to display
        # Work backwards from the scroll position to collect enough messages to fill the screen
        end_index = buffer_size - self.scroll_offset  # Where to end (exclusive)

        # Collect messages backwards until we have enough screen lines
        messages_to_display = []
        total_screen_lines = 0
        start_index = end_index - 1

        while start_index >= 0 and total_screen_lines < log_area_height:
            message, style = self.scrollback_buffer[start_index]
            visual_lines = self._calculate_visual_lines(message)

            # Add this message to the front of our display list
            messages_to_display.insert(0, (start_index, message, style, visual_lines))
            total_screen_lines += visual_lines
            start_index -= 1

        # Display the collected messages
        current_line = log_start_line

        for idx, message, style, msg_lines in messages_to_display:
            # Stop if we're past the screen
            if current_line + msg_lines > self.term.height:
                break

            print(self.term.move(current_line, 0), end='', flush=True)

            # Same logic as write() - check for ANSI codes
            if '\033[' in message or '\x1b[' in message:
                # Has ANSI codes - print directly to preserve them
                if style:
                    self.console.print(f"[{style}]{message}[/]")
                else:
                    print(message, flush=True)
            else:
                # No ANSI codes - use Rich console for proper formatting
                if style:
                    self.console.print(f"[{style}]{message}[/]")
                else:
                    self.console.print(message)

            current_line += msg_lines

        # Draw scroll indicator
        self._draw_scroll_indicator()

        # Ensure cursor is hidden after redraw (in case console.print changed it)
        if not self.in_input_mode:
            print('\033[?25l', end='', flush=True)

    def _draw_scroll_indicator(self):
        """Draw scroll position indicator"""
        if self.scroll_offset == 0:
            return  # At bottom, no indicator needed

        buffer_size = len(self.scrollback_buffer)
        # Show indicator on the temp status line
        indicator = f"[Scrolled back {self.scroll_offset} lines | {buffer_size} total | Press END to jump to bottom]"
        output = f'\033[{self.temp_status_line};1H\033[K'
        output += f"\033[2m\033[3m{indicator}\033[0m"
        print(output, end='', flush=True)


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
