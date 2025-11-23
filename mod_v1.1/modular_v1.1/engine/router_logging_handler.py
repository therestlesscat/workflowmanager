"""
Router Logging Handler - Routes Python logging to OutputRouter

Intercepts all logging calls and forwards them to OutputRouter
so they appear in the scrolling content pane.
"""

import logging
import sys
from typing import Optional


class RouterLoggingHandler(logging.Handler):
    """
    Logging handler that routes messages to OutputRouter
    """

    def __init__(self, router):
        """
        Initialize handler

        Args:
            router: OutputRouter instance
        """
        super().__init__()
        self.router = router

    def emit(self, record: logging.LogRecord):
        """
        Emit a log record to the router

        Args:
            record: LogRecord to emit
        """
        try:
            msg = self.format(record)

            # Check if router is available
            if not hasattr(self.router, 'enabled') or not self.router.enabled:
                # Fallback to print if router not ready
                print(msg, file=sys.stderr)
                return

            # Route based on log level
            if record.levelno >= logging.ERROR:
                self.router.write_error(msg)
            elif record.levelno >= logging.WARNING:
                self.router.write_warning(msg)
            elif record.levelno >= logging.INFO:
                self.router.write_info(msg)
            else:  # DEBUG
                self.router.write_debug(msg)

        except Exception:
            # Fallback to stderr if router fails
            try:
                import sys
                print(self.format(record), file=sys.stderr)
            except:
                pass
