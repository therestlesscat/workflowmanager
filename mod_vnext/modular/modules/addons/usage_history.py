"""
Usage History Addon

Tracks when options were last selected and applies time-based colors.
Helps users avoid recently used options for variety.
"""

from datetime import datetime
from typing import Dict, Any, List, Optional

from .base import Addon, AddonRegistry


@AddonRegistry.register
class UsageHistoryAddon(Addon):
    """
    Addon that tracks and displays usage history for selection options.

    Inputs:
        track_key_format: Format string for option key (e.g., '{label}', '{id}')
        colors: List of time-based color rules:
            [
                {'max_hours': 24, 'color': '#FF00FF'},   # Recently used
                {'max_hours': 72, 'color': '#FFFF00'},   # Moderately recent
                {'max_hours': 120, 'color': '#00AA00'},  # Good to reuse
                {'color': '#00FF00'}                      # Very old / never used
            ]

    Output per item:
        {
            'last_used': '2025-12-05T10:30:00' or None,
            'color': '#FF00FF' or None
        }
    """

    @property
    def addon_id(self) -> str:
        return "addons.usage_history"

    def process(
        self,
        items: List[Dict[str, Any]],
        inputs: Dict[str, Any],
        context: Any
    ) -> Dict[int, Dict[str, Any]]:
        """Load usage history and compute colors for each item."""
        result = {}

        track_key_format = inputs.get('track_key_format', '{label}')
        colors = inputs.get('colors', [])

        # Get context values
        step_id = getattr(context, 'step_id', None)
        module_name = getattr(context, 'current_module_name', None)
        db = getattr(context, 'db', None)
        workflow_template_name = getattr(context, 'workflow_template_name', None)

        if not step_id:
            raise ValueError("UsageHistoryAddon: context.step_id is required")
        if not db:
            raise ValueError("UsageHistoryAddon: context.db is required")
        if not workflow_template_name:
            raise ValueError("UsageHistoryAddon: context.workflow_template_name is required")

        # Load usage history from DB
        usage_history = db.get_option_usage(workflow_template_name, step_id, module_name)

        for idx, item in enumerate(items):
            option_key = self._get_option_key(item, track_key_format)
            last_used = usage_history.get(option_key)

            if last_used:
                hours_ago = self._get_hours_ago(last_used)
                color = self.get_color_for_value(hours_ago, colors, 'max_hours')
                result[idx] = {
                    'last_used': last_used,
                    'color': color
                }
            else:
                # Never used - get default color (rule without max_hours)
                default_color = None
                for rule in colors:
                    if 'max_hours' not in rule and 'color' in rule:
                        default_color = rule['color']
                        break
                result[idx] = {
                    'last_used': None,
                    'color': default_color
                }

        return result

    def on_selection(
        self,
        selected_indices: List[int],
        items: List[Dict[str, Any]],
        inputs: Dict[str, Any],
        context: Any
    ) -> None:
        """Save usage timestamp for selected items."""
        track_key_format = inputs.get('track_key_format', '{label}')

        step_id = getattr(context, 'step_id', None)
        module_name = getattr(context, 'current_module_name', None)
        db = getattr(context, 'db', None)
        workflow_template_name = getattr(context, 'workflow_template_name', None)

        if not step_id:
            raise ValueError("UsageHistoryAddon.on_selection: context.step_id is required")
        if not db:
            raise ValueError("UsageHistoryAddon.on_selection: context.db is required")
        if not workflow_template_name:
            raise ValueError("UsageHistoryAddon.on_selection: context.workflow_template_name is required")

        now = datetime.now().isoformat()

        for idx in selected_indices:
            if idx < len(items):
                item = items[idx]
                option_key = self._get_option_key(item, track_key_format)
                db.update_option_usage(workflow_template_name, step_id, module_name, option_key, now)

    def _get_option_key(self, item: Dict[str, Any], key_format: str) -> str:
        """Extract key from item using format string."""
        if not isinstance(item, dict):
            return str(item)

        key = key_format
        for field, value in item.items():
            placeholder = f'{{{field}}}'
            if placeholder in key:
                key = key.replace(placeholder, str(value))
        return key

    def _get_hours_ago(self, timestamp_str: str) -> Optional[float]:
        """Calculate hours since timestamp."""
        if not timestamp_str:
            return None

        try:
            timestamp = datetime.fromisoformat(timestamp_str.replace('Z', '+00:00'))
            now = datetime.now(timestamp.tzinfo) if timestamp.tzinfo else datetime.now()
            delta = now - timestamp
            return delta.total_seconds() / 3600
        except:
            return None
