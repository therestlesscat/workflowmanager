"""
Select From List Module - User selects from a list of options
"""

import os
import json
from datetime import datetime
from typing import Dict, Any, List, Optional, Tuple
from engine.module_interface import (
    InteractiveModule, ModuleInput, ModuleOutput, ModuleExecutionError,
    InteractionType, InteractionRequest, InteractionResponse, SelectOption
)
from engine.context_utils import require_step_id


# ANSI color codes for compatibility highlighting
class Colors:
    RESET = '\033[0m'

    # Compatibility colors (6 tiers)
    COMPAT_EXCELLENT = '\033[38;5;48m'  # >95% - Teal/sea green (256-color mode)
    COMPAT_VERY_HIGH = '\033[92m'    # 85-95% - Bright green
    COMPAT_HIGH = '\033[96m'         # 60-85% - Cyan
    COMPAT_MEDIUM = '\033[93m'       # 40-60% - Bright yellow
    COMPAT_LOW = '\033[90m'          # 20-40% - Dim/gray
    COMPAT_VERY_LOW = '\033[90m'     # <20% - Dim/gray

    # Time-based colors for usage history (4 tiers)
    TIME_RECENT = '\033[35m'         # 0-24h - Magenta (recently used, consider avoiding)
    TIME_MODERATE = '\033[93m'       # 24-72h - Yellow (moderately recent)
    TIME_OLD = '\033[32m'            # 72-120h - Green (good to use again)
    TIME_VERY_OLD = '\033[92m'       # >120h - Bright green (very safe to reuse)

    # Legacy aliases for backwards compatibility
    GREEN = '\033[92m'
    YELLOW = '\033[93m'
    DIM = '\033[90m'
    CYAN = '\033[96m'


def _get_time_ago(timestamp_str: str) -> str:
    """Convert ISO timestamp to human-readable 'X ago' format"""
    try:
        timestamp = datetime.fromisoformat(timestamp_str.replace('Z', '+00:00'))
        now = datetime.now(timestamp.tzinfo) if timestamp.tzinfo else datetime.now()
        delta = now - timestamp

        if delta.days > 30:
            months = delta.days // 30
            return f"{months}mo ago"
        elif delta.days > 0:
            return f"{delta.days}d ago"
        elif delta.seconds > 3600:
            hours = delta.seconds // 3600
            return f"{hours}h ago"
        elif delta.seconds > 60:
            minutes = delta.seconds // 60
            return f"{minutes}m ago"
        else:
            return "just now"
    except:
        return "unknown"


def _get_time_based_color(timestamp_str: str) -> str:
    """
    Get color based on how recently the option was used.
    - 0-24h: Red (recently used, should avoid)
    - 24-72h: Yellow (moderately recent)
    - 72-120h: Green (good to use again)
    - >120h: Bright green (very safe to reuse)
    - Never used: No color
    """
    if not timestamp_str:
        return Colors.RESET

    try:
        timestamp = datetime.fromisoformat(timestamp_str.replace('Z', '+00:00'))
        now = datetime.now(timestamp.tzinfo) if timestamp.tzinfo else datetime.now()
        delta = now - timestamp
        hours = delta.total_seconds() / 3600

        if hours < 24:
            return Colors.TIME_RECENT      # 0-24h - Red
        elif hours < 72:
            return Colors.TIME_MODERATE    # 24-72h - Yellow
        elif hours < 120:
            return Colors.TIME_OLD         # 72-120h - Green
        else:
            return Colors.TIME_VERY_OLD    # >120h - Bright green
    except:
        return Colors.RESET


def _load_usage_history(history_file: str) -> Dict[str, Any]:
    """Load usage history from JSON file"""
    if not os.path.exists(history_file):
        return {}
    try:
        with open(history_file, 'r', encoding='utf-8') as f:
            return json.load(f)
    except:
        return {}


def _save_usage_history(history_file: str, history: Dict[str, Any]):
    """Save usage history to JSON file"""
    os.makedirs(os.path.dirname(history_file), exist_ok=True)
    with open(history_file, 'w', encoding='utf-8') as f:
        json.dump(history, f, indent=2, ensure_ascii=False)


def _get_option_key(option: Any, key_format: str, is_tabular: bool) -> str:
    """Extract key from option using format string"""
    if is_tabular and isinstance(option, dict):
        # Replace placeholders with actual values from option keys
        key = key_format
        for field in option.keys():
            if f'{{{field}}}' in key:
                key = key.replace(f'{{{field}}}', str(option.get(field, '')))
        return key
    else:
        # For string options, the option itself is the key
        return str(option)


def _calculate_tag_compatibility(source_tags: Dict[str, List[Dict]], target_tags: Dict[str, List[Dict]]) -> float:
    """
    Calculate compatibility score between two tag sets using AVG method.

    For each category present in both source and target:
    1. Find matching tags (same tag name in both)
    2. Calculate match score as: min(source_value, target_value) for each matching tag
    3. Sum all match scores for the category
    4. Average across all categories

    Returns: float between 0-100 representing compatibility percentage
    """
    if not source_tags or not target_tags:
        return 0.0

    category_scores = []

    for category, source_tag_list in source_tags.items():
        if category not in target_tags:
            continue

        target_tag_list = target_tags[category]

        # Build lookup for target tags
        target_lookup = {t['tag']: t['value'] for t in target_tag_list}

        # Calculate match score for this category
        category_score = 0.0
        for source_tag in source_tag_list:
            tag_name = source_tag['tag']
            source_value = source_tag['value']

            if tag_name in target_lookup:
                target_value = target_lookup[tag_name]
                # Match contribution is the minimum of the two values
                category_score += min(source_value, target_value)

        category_scores.append(category_score)

    if not category_scores:
        return 0.0

    # Average across all categories
    return sum(category_scores) / len(category_scores)


def _flatten_selections(selections: List) -> List[Dict]:
    """
    Flatten a mixed list of selections (arrays and single objects) into a flat list.
    Handles: [array_of_options, single_option, array_of_options, ...]
    """
    flattened = []
    for item in selections:
        if isinstance(item, list):
            # Item is an array (e.g., tone_selection which is multi-select)
            flattened.extend(item)
        elif isinstance(item, dict):
            # Item is a single object (e.g., theme_selection)
            flattened.append(item)
        # Skip None or other non-dict/list items
    return flattened


def _aggregate_selected_tags(selected_options: List) -> Dict[str, List[Dict]]:
    """
    Aggregate tags from multiple selected options.
    For each category, combine tags by taking the max value for each unique tag.
    Handles mixed inputs (arrays and single objects).
    """
    # First flatten in case we have mixed arrays and single objects
    flat_options = _flatten_selections(selected_options)

    aggregated = {}

    for option in flat_options:
        if not isinstance(option, dict) or 'tags' not in option:
            continue

        for category, tag_list in option['tags'].items():
            if category not in aggregated:
                aggregated[category] = {}

            for tag_entry in tag_list:
                tag_name = tag_entry['tag']
                tag_value = tag_entry['value']

                # Keep the maximum value for each tag
                if tag_name not in aggregated[category]:
                    aggregated[category][tag_name] = tag_value
                else:
                    aggregated[category][tag_name] = max(aggregated[category][tag_name], tag_value)

    # Convert back to list format
    result = {}
    for category, tag_dict in aggregated.items():
        result[category] = [{'tag': k, 'value': v} for k, v in tag_dict.items()]

    return result


def _get_compatibility_color(score: float, high_threshold: float = 60.0, medium_threshold: float = 40.0) -> str:
    """
    Get ANSI color code based on compatibility score.
    Uses 6 tiers for more granular feedback:
    - >95%: Excellent (bright green)
    - 85-95%: Very high (green)
    - 60-85%: High (yellow)
    - 40-60%: Medium (dark yellow/orange)
    - 20-40%: Low (light red)
    - <20%: Very low (dim/gray)
    """
    if score >= 95:
        return Colors.COMPAT_EXCELLENT
    elif score >= 85:
        return Colors.COMPAT_VERY_HIGH
    elif score >= 60:
        return Colors.COMPAT_HIGH
    elif score >= 40:
        return Colors.COMPAT_MEDIUM
    elif score >= 20:
        return Colors.COMPAT_LOW
    else:
        return Colors.COMPAT_VERY_LOW


def _calculate_option_compatibilities(
    options: List[Dict],
    previous_selections: List[Dict],
    high_threshold: float = 60.0,
    medium_threshold: float = 40.0
) -> List[Tuple[int, float, str]]:
    """
    Calculate compatibility scores for all options based on previous selections.

    Returns: List of (option_index, score, color_code) tuples
    """
    if not previous_selections:
        return [(i, 0.0, Colors.RESET) for i in range(len(options))]

    # Aggregate tags from all previous selections
    aggregated_tags = _aggregate_selected_tags(previous_selections)

    if not aggregated_tags:
        return [(i, 0.0, Colors.RESET) for i in range(len(options))]

    results = []
    for i, option in enumerate(options):
        if not isinstance(option, dict) or 'tags' not in option:
            results.append((i, 0.0, Colors.RESET))
            continue

        score = _calculate_tag_compatibility(aggregated_tags, option['tags'])
        color = _get_compatibility_color(score, high_threshold, medium_threshold)
        results.append((i, score, color))

    return results


class SelectFromListModule(InteractiveModule):
    """
    Module for user selection from a list of options.
    Supports both string options and tabular data (objects with id/label/description).
    Supports multi-select mode for selecting multiple options.

    Inputs:
        - prompt: Text prompt to display to user
        - options: List of options (strings or objects with id/label/description)
        - default: Default option index (0-based) if user presses Enter (optional)
        - show_index: Whether to show option numbers (default: True)
        - multi_select: Whether to allow multiple selections (default: False)

    Outputs:
        - value: Selected option value(s) (single string or array of strings)
        - selected_option: Full selected option text(s) (single or array)
        - index: Index(es) of selected option(s) (single number or array)
        - selected_options: Array of full selected option objects (for multi-select with tabular data)
    """

    @property
    def module_id(self) -> str:
        return "user.select_from_list"

    @property
    def inputs(self) -> List[ModuleInput]:
        return [
            ModuleInput(
                name="prompt",
                type="string",
                required=True,
                description="Prompt text to display to user"
            ),
            ModuleInput(
                name="options",
                type="array",
                required=True,
                description="List of options to choose from"
            ),
            ModuleInput(
                name="default",
                type="number",
                required=False,
                default=None,
                description="Default option index (0-based)"
            ),
            ModuleInput(
                name="show_index",
                type="boolean",
                required=False,
                default=True,
                description="Whether to show option numbers"
            ),
            ModuleInput(
                name="multi_select",
                type="boolean",
                required=False,
                default=False,
                description="Whether to allow multiple selections"
            ),
            ModuleInput(
                name="track_usage",
                type="boolean",
                required=False,
                default=False,
                description="Whether to track and display last usage time for options"
            ),
            ModuleInput(
                name="history_key_format",
                type="string",
                required=False,
                default=None,
                description="Format string for option key (e.g., '{name}', '{id}', '{id}_{name}'). Required if track_usage is True."
            ),
            ModuleInput(
                name="history_file",
                type="string",
                required=False,
                default=None,
                description="Path to usage history file. If not provided, uses workflow's history folder."
            ),
            ModuleInput(
                name="show_compatibility",
                type="boolean",
                required=False,
                default=False,
                description="Whether to show compatibility highlighting based on previous selections"
            ),
            ModuleInput(
                name="previous_selections",
                type="array",
                required=False,
                default=None,
                description="Array of previously selected option objects with tags for compatibility calculation"
            ),
            ModuleInput(
                name="compatibility_high_threshold",
                type="number",
                required=False,
                default=60.0,
                description="Score threshold for high compatibility (green). Default: 60"
            ),
            ModuleInput(
                name="compatibility_medium_threshold",
                type="number",
                required=False,
                default=40.0,
                description="Score threshold for medium compatibility (yellow). Default: 40"
            ),
            ModuleInput(
                name="display_before",
                type="object",
                required=False,
                default=None,
                description="Data to display before the options. Object with 'type' and 'data' fields."
            )
        ]

    @property
    def outputs(self) -> List[ModuleOutput]:
        return [
            ModuleOutput(
                name="value",
                type="string",
                description="Selected option value(s) (single string or comma-separated for multi-select)"
            ),
            ModuleOutput(
                name="selected_option",
                type="string",
                description="Full selected option text(s) (single or comma-separated for multi-select)"
            ),
            ModuleOutput(
                name="index",
                type="number",
                description="Index of selected option (0-based, first index for multi-select)"
            ),
            ModuleOutput(
                name="selected_options",
                type="array",
                description="Array of full selected option objects (for multi-select)"
            ),
            ModuleOutput(
                name="retry_requested",
                type="boolean",
                description="Whether retry was requested"
            ),
            ModuleOutput(
                name="jump_back_requested",
                type="boolean",
                description="Whether jump back was requested"
            ),
            ModuleOutput(
                name="jump_back_target",
                type="string",
                description="Target for jump back (option ID)"
            )
        ]

    def requires_interaction(self) -> bool:
        """This module always requires user interaction"""
        return True

    def get_interaction_request(
        self,
        inputs: Dict[str, Any],
        context
    ) -> Optional[InteractionRequest]:
        """Build the interaction request for selection"""
        prompt = inputs['prompt']
        options = inputs['options']
        default = self.get_input_value(inputs, 'default')
        multi_select = self.get_input_value(inputs, 'multi_select')
        show_compatibility = self.get_input_value(inputs, 'show_compatibility')
        previous_selections = self.get_input_value(inputs, 'previous_selections') or []
        compatibility_high_threshold = self.get_input_value(inputs, 'compatibility_high_threshold')
        compatibility_medium_threshold = self.get_input_value(inputs, 'compatibility_medium_threshold')
        track_usage = self.get_input_value(inputs, 'track_usage')
        history_key_format = self.get_input_value(inputs, 'history_key_format')
        history_file = self.get_input_value(inputs, 'history_file')
        display_before = self.get_input_value(inputs, 'display_before')

        # Check if options are tabular (support both 'label' and 'name' fields)
        is_tabular = (
            len(options) > 0 and
            isinstance(options[0], dict) and
            ('label' in options[0] or 'name' in options[0])
        )

        # Calculate compatibility scores if enabled
        compatibility_map = {}
        if show_compatibility and previous_selections:
            compatibility_results = _calculate_option_compatibilities(
                options,
                previous_selections,
                compatibility_high_threshold,
                compatibility_medium_threshold
            )
            for idx, score, color in compatibility_results:
                compatibility_map[idx] = {"score": score, "color": color}

        # Load usage history if tracking
        usage_history_data = {}
        if track_usage:
            step_id = getattr(context, 'step_id', None)
            if not step_id:
                raise ValueError("context.step_id is not set - cannot track usage without step_id")
            module_name = getattr(context, 'current_module_name', self.module_id)

            # Try to get from database first
            db = getattr(context, 'db', None)
            workflow_path = getattr(context, 'workflow_path', None)
            if db and workflow_path:
                module_history = db.get_option_usage(workflow_path, step_id, module_name)
            else:
                # Fallback to file-based storage
                workflow_path = getattr(context, 'workflow_path', None)
                if not history_file:
                    if workflow_path:
                        history_file = os.path.join(workflow_path, 'history', 'option_usage.json')
                    else:
                        history_file = 'option_usage.json'
                elif not os.path.isabs(history_file) and workflow_path:
                    history_file = os.path.join(workflow_path, history_file)

                usage_history = _load_usage_history(history_file)
                step_history = usage_history.get(step_id, {})
                module_history = step_history.get(module_name, {})

            # Match options to history
            for i, option in enumerate(options):
                option_key = _get_option_key(option, history_key_format, is_tabular)
                last_used = module_history.get(option_key)
                if last_used:
                    usage_history_data[i] = {
                        "last_used": last_used,
                        "time_ago": _get_time_ago(last_used)
                    }

        # Build SelectOption list
        select_options = []
        for i, opt in enumerate(options):
            if is_tabular:
                # Support both 'label' and 'name' fields
                label = opt.get('label') or opt.get('name', '')
                description = opt.get('description', '')
                opt_id = opt.get('id', label)

                # Skip hidden options
                if not label and not description:
                    continue

                metadata = dict(opt)  # Include all original data
                metadata['_index'] = i
                if i in compatibility_map:
                    metadata['compatibility'] = compatibility_map[i]
                if i in usage_history_data:
                    metadata['usage'] = usage_history_data[i]

                select_options.append(SelectOption(
                    id=str(opt_id),
                    label=label,
                    description=description,
                    metadata=metadata
                ))
            else:
                select_options.append(SelectOption(
                    id=str(opt),
                    label=str(opt),
                    description="",
                    metadata={"_index": i}
                ))

        # Get retryable config from context (set by workflow processor)
        retryable = getattr(context, 'retryable', None)

        return InteractionRequest(
            interaction_type=InteractionType.SELECT_FROM_LIST,
            interaction_id=f"select_{id(self)}",
            prompt=prompt,
            options=select_options,
            min_selections=1,
            max_selections=len(options) if multi_select else 1,
            default_selection=default,
            display_data={
                "is_tabular": is_tabular,
                "show_compatibility": show_compatibility,
                "track_usage": track_usage,
                "history_file": history_file,
                "history_key_format": history_key_format,
                "display_before": display_before,
                "retryable": retryable
            },
            context={
                "module_id": self.module_id,
                "step_id": require_step_id(context)
            }
        )

    def execute_with_response(
        self,
        inputs: Dict[str, Any],
        context,
        response: InteractionResponse
    ) -> Dict[str, Any]:
        """Execute with the user's selection response"""
        if response.cancelled:
            raise ModuleExecutionError(
                self.module_id,
                "User cancelled selection",
                None
            )

        # Handle special actions
        if response.jump_back_requested:
            return {
                "value": "",
                "selected_option": None,
                "index": -1,
                "selected_options": [],
                "retry_requested": False,
                "jump_back_requested": True,
                "jump_back_target": response.jump_back_target
            }

        if response.retry_requested:
            return {
                "value": "",
                "selected_option": None,
                "index": -1,
                "selected_options": [],
                "retry_requested": True,
                "jump_back_requested": False,
                "jump_back_target": ""
            }

        # Process selection
        options = inputs['options']
        multi_select = self.get_input_value(inputs, 'multi_select')
        track_usage = self.get_input_value(inputs, 'track_usage')
        history_key_format = self.get_input_value(inputs, 'history_key_format')

        # Get the original indices from metadata
        selected_indices = []
        for sel_opt in response.selected_options:
            idx = sel_opt.get('metadata', {}).get('_index')
            if idx is not None:
                selected_indices.append(idx)
            elif sel_opt.get('_index') is not None:
                selected_indices.append(sel_opt['_index'])

        # Fallback to response.selected_indices if metadata didn't work
        if not selected_indices and response.selected_indices:
            selected_indices = response.selected_indices

        is_tabular = (
            len(options) > 0 and
            isinstance(options[0], dict) and
            ('label' in options[0] or 'name' in options[0])
        )

        # Build result
        if multi_select or len(selected_indices) > 1:
            selected_items = [options[idx] for idx in selected_indices]
            values = []
            for item in selected_items:
                if is_tabular:
                    values.append(item.get('label') or item.get('name', str(item)))
                else:
                    values.append(str(item))

            result = {
                "value": ", ".join(values),
                "selected_option": ", ".join(values),
                "index": selected_indices[0] if selected_indices else 0,
                "selected_options": selected_items,
                "retry_requested": False,
                "jump_back_requested": False,
                "jump_back_target": ""
            }
        else:
            selected_index = selected_indices[0] if selected_indices else 0
            selected_item = options[selected_index]

            if is_tabular:
                value = selected_item.get('label') or selected_item.get('name', str(selected_item))
                option_id = selected_item.get('id', value)
                selected_option = selected_item
            else:
                value = str(selected_item)
                option_id = value
                selected_option = selected_item

            result = {
                "value": value,
                "selected_option": selected_option,
                "index": selected_index,
                "selected_options": [selected_item],
                "retry_requested": False,
                "jump_back_requested": False,
                "jump_back_target": ""
            }

            # Check for special behaviors
            if option_id == "refine" or option_id == "retry":
                result["retry_requested"] = True
            elif isinstance(option_id, str) and option_id.startswith("restart_"):
                result["jump_back_requested"] = True
                result["jump_back_target"] = option_id

        # Save usage history
        if track_usage:
            step_id = getattr(context, 'step_id', None)
            if not step_id:
                raise ValueError("context.step_id is not set - cannot track usage without step_id")
            module_name = getattr(context, 'current_module_name', self.module_id)
            now = datetime.now().isoformat()

            # Try to save to database first
            db = getattr(context, 'db', None)
            workflow_path = getattr(context, 'workflow_path', None)
            if db and workflow_path:
                for idx in selected_indices:
                    option = options[idx]
                    option_key = _get_option_key(option, history_key_format, is_tabular)
                    db.update_option_usage(workflow_path, step_id, module_name, option_key, now)
            else:
                # Fallback to file-based storage
                history_file = self.get_input_value(inputs, 'history_file')
                workflow_path = getattr(context, 'workflow_path', None)
                if not history_file:
                    if workflow_path:
                        history_file = os.path.join(workflow_path, 'history', 'option_usage.json')
                    else:
                        history_file = 'option_usage.json'
                elif not os.path.isabs(history_file) and workflow_path:
                    # Resolve relative paths against workflow_path
                    history_file = os.path.join(workflow_path, history_file)

                usage_history = _load_usage_history(history_file)

                if step_id not in usage_history:
                    usage_history[step_id] = {}
                if module_name not in usage_history[step_id]:
                    usage_history[step_id][module_name] = {}

                for idx in selected_indices:
                    option = options[idx]
                    option_key = _get_option_key(option, history_key_format, is_tabular)
                    usage_history[step_id][module_name][option_key] = now

                _save_usage_history(history_file, usage_history)

        return result
