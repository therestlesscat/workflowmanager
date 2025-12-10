"""
TUI Event Renderer

Renders WorkflowEvents to console with colors and formatting.
"""

import sys

from contracts import WorkflowEvent, EventType, MessageLevel
from .colors import Colors, LEVEL_COLORS


class EventRenderer:
    """
    Renders WorkflowEvents to console with colors.

    This class handles the display of all event types, applying appropriate
    colors and formatting based on the event's message level.
    """

    def __init__(self, use_colors: bool = True, verbose: bool = False):
        """
        Initialize the event renderer.

        Args:
            use_colors: Whether to use ANSI colors (disable for piped output)
            verbose: Whether to show DEBUG level messages
        """
        self.use_colors = use_colors
        self.verbose = verbose

        # Check if stdout supports colors
        if use_colors:
            try:
                self.use_colors = hasattr(sys.stdout, 'isatty') and sys.stdout.isatty()
            except Exception:
                self.use_colors = False

    def _colorize(self, text: str, level: MessageLevel) -> str:
        """Apply color to text based on message level."""
        if not self.use_colors:
            return text

        color = LEVEL_COLORS.get(level, '')
        if color:
            return f"{color}{text}{Colors.RESET}"
        return text

    def render(self, event: WorkflowEvent) -> None:
        """
        Render a workflow event to console.

        Args:
            event: The WorkflowEvent to render
        """
        # Skip DEBUG if not verbose
        if event.level == MessageLevel.DEBUG and not self.verbose:
            return

        # Route to specific renderer based on event type
        renderers = {
            EventType.MESSAGE: self._render_message,
            EventType.PROGRESS: self._render_progress,
            EventType.STATUS: self._render_status,
            EventType.MODULE_START: self._render_module_start,
            EventType.MODULE_COMPLETE: self._render_module_complete,
            EventType.MODULE_ERROR: self._render_module_error,
            EventType.WORKFLOW_START: self._render_workflow_start,
            EventType.WORKFLOW_COMPLETE: self._render_workflow_complete,
            EventType.WORKFLOW_ERROR: self._render_workflow_error,
            EventType.NEEDS_INPUT: self._render_needs_input,
            EventType.DATA_SAVED: self._render_data_saved,
            EventType.DATA_LOADED: self._render_data_loaded,
        }

        renderer = renderers.get(event.event_type, self._render_message)
        renderer(event)

    def _render_message(self, event: WorkflowEvent) -> None:
        """Render a simple message event."""
        if event.message:
            print(self._colorize(event.message, event.level))

    def _render_progress(self, event: WorkflowEvent) -> None:
        """Render a progress event."""
        progress_bar = f"[{event.current_step}/{event.total_steps}]"
        message = f"{progress_bar} {event.step_name}"
        print(self._colorize(message, MessageLevel.HEADER))

    def _render_status(self, event: WorkflowEvent) -> None:
        """Render a status change event."""
        print(self._colorize(f"Status: {event.message}", event.level))

    def _render_module_start(self, event: WorkflowEvent) -> None:
        """Render module start event."""
        separator = "─" * 80
        print(self._colorize(separator, MessageLevel.MUTED))
        print(self._colorize(event.message, MessageLevel.HEADER))
        if event.module_name:
            print(self._colorize(event.module_name, MessageLevel.MUTED))

    def _render_module_complete(self, event: WorkflowEvent) -> None:
        """Render module completion event."""
        print(self._colorize(f"✓ {event.message}", MessageLevel.SUCCESS))

    def _render_module_error(self, event: WorkflowEvent) -> None:
        """Render module error event."""
        print(self._colorize(f"✗ {event.message}", MessageLevel.ERROR))
        if event.error:
            print(self._colorize(f"  Error: {event.error}", MessageLevel.ERROR))

    def _render_workflow_start(self, event: WorkflowEvent) -> None:
        """Render workflow start event."""
        separator = "=" * 80
        print(self._colorize(separator, MessageLevel.HEADER))
        print(self._colorize(f"Starting workflow: {event.message}", MessageLevel.HEADER))
        print(self._colorize(separator, MessageLevel.HEADER))
        print()

    def _render_workflow_complete(self, event: WorkflowEvent) -> None:
        """Render workflow completion event."""
        separator = "=" * 80
        print()
        print(self._colorize(separator, MessageLevel.SUCCESS))
        print(self._colorize(event.message, MessageLevel.SUCCESS))
        print(self._colorize(separator, MessageLevel.SUCCESS))

    def _render_workflow_error(self, event: WorkflowEvent) -> None:
        """Render workflow error event."""
        separator = "=" * 80
        print()
        print(self._colorize(separator, MessageLevel.ERROR))
        print(self._colorize(event.message, MessageLevel.ERROR))
        print(self._colorize(separator, MessageLevel.ERROR))

    def _render_needs_input(self, event: WorkflowEvent) -> None:
        """Render needs-input event (just a placeholder, actual input handled elsewhere)."""
        # The actual interaction rendering is handled by CLIInteractionHandler
        # This is just a marker that input is needed
        pass

    def _render_data_saved(self, event: WorkflowEvent) -> None:
        """Render data saved event."""
        print(self._colorize(f"💾 {event.message}", MessageLevel.MUTED))

    def _render_data_loaded(self, event: WorkflowEvent) -> None:
        """Render data loaded event."""
        print(self._colorize(f"📂 {event.message}", MessageLevel.MUTED))
