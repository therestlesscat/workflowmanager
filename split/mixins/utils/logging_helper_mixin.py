"""
Logging and nested data utilities

Mixin for WorkflowProcessor class.
Contains methods: _log_nested_dict, _get_nested_value
NO LOGIC CHANGES - exact copy of original code
"""

from typing import Dict, List, Optional, Any

class LoggingHelperMixin:
    """Mixin class containing logging and nested data utilities."""

    def _log_nested_dict(self, d: dict, indent: int = 0) -> None:
        """Helper method to log nested dictionary structures with proper indentation."""
        for key, value in d.items():
            if isinstance(value, list):
                self.logger.info(f"{' ' * indent}{key}:")
                for item in value:
                    if isinstance(item, dict):
                        self._log_nested_dict(item, indent + 2)
                    else:
                        self.logger.info(f"{' ' * (indent + 2)}- {item}")
            elif isinstance(value, dict):
                self.logger.info(f"{' ' * indent}{key}:")
                self._log_nested_dict(value, indent + 2)
            else:
                self.logger.info(f"{' ' * indent}{key}: {value}")


    def _get_nested_value(self, data: dict, path: str) -> any:
        """Get a value from nested dictionary using dot notation path with array indexing support."""
        import re

        # Split path and handle array indices like "animation_plan[0].element"
        parts = []
        for part in path.split('.'):
            # Check if this part has array indexing
            match = re.match(r'^([^\[]+)\[(\d+)\]$', part)
            if match:
                parts.append(match.group(1))  # The key
                parts.append(int(match.group(2)))  # The index as integer
            else:
                parts.append(part)

        value = data
        for part in parts:
            if isinstance(part, int):
                # Array index
                if isinstance(value, list) and 0 <= part < len(value):
                    value = value[part]
                else:
                    return None
            else:
                # Dictionary key
                if isinstance(value, dict) and part in value:
                    value = value[part]
                else:
                    return None

        return value


