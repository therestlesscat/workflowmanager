"""
Logging utilities for workflow processor.

Copied from workflow_processor.py:19-52
"""

import logging
from colorlog import ColoredFormatter


# Copied from workflow_processor.py:19-36
class ConditionalFormatter(ColoredFormatter):
    """Custom formatter that shows level name only for WARNING and ERROR in non-verbose mode."""

    def __init__(self, fmt, log_colors, verbose):
        super().__init__(fmt, log_colors=log_colors)
        self.verbose = verbose
        self.base_fmt = fmt

    def format(self, record):
        # In non-verbose mode, add level prefix only for WARNING and above
        if not self.verbose and record.levelno >= logging.WARNING:
            self._fmt = "%(log_color)s%(levelname)-8s%(reset)s %(message)s"
            self._style._fmt = self._fmt
        else:
            self._fmt = self.base_fmt
            self._style._fmt = self._fmt
        return super().format(record)


# Copied from workflow_processor.py:38-52
def setup_logging(verbose: bool = False) -> logging.Logger:
    """
    Configure logging with colors and conditional formatting.

    Args:
        verbose: If True, show all log levels with prefixes. If False, hide INFO prefix.

    Returns:
        Configured logger instance
    """
    logger = logging.getLogger(__name__)
    logger.setLevel(logging.DEBUG if verbose else logging.INFO)

    # Remove existing handlers
    logger.handlers = []

    # Create console handler with color formatting
    handler = logging.StreamHandler()
    handler.setLevel(logging.DEBUG if verbose else logging.INFO)

    # Define log format
    log_format = "%(log_color)s%(levelname)-8s%(reset)s %(message)s" if verbose else "%(message)s"

    # Define log colors
    log_colors = {
        'DEBUG': 'cyan',
        'INFO': 'white',
        'WARNING': 'yellow',
        'ERROR': 'red',
        'CRITICAL': 'red,bg_white',
    }

    # Create formatter with conditional behavior
    formatter = ConditionalFormatter(
        fmt=log_format,
        log_colors=log_colors,
        verbose=verbose
    )

    handler.setFormatter(formatter)
    logger.addHandler(handler)

    return logger
