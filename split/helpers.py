"""
Helper classes and utilities for the workflow processor.
Extracted from workflow_processor.py - no changes to logic.
"""

import logging
from logging import Formatter
import threading
import time
from colorlog import ColoredFormatter

class ValidationRerunRequested(Exception):
    """Raised when user requests to regenerate from execution 2 after validation."""
    pass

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

def timer_worker(stop_event, logger):
    """Background worker to display elapsed time."""
    start_time = time.time()
    while not stop_event.is_set():
        elapsed = time.time() - start_time
        print(f"\rWaiting for API response... {elapsed:.1f}s", end="", flush=True)
        time.sleep(0.1)  # Update every 0.1 seconds

