"""
Select From List Module - User selects from a list of options
"""

import os
import json
from datetime import datetime
from typing import Dict, Any, List, Optional
from engine.module_interface import Module, ModuleInput, ModuleOutput, ModuleExecutionError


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


class SelectFromListModule(Module):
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

    def execute(self, inputs: Dict[str, Any], context) -> Dict[str, Any]:
        """Execute option selection"""
        try:
            prompt = inputs['prompt']
            options = inputs['options']
            default = self.get_input_value(inputs, 'default')
            show_index = self.get_input_value(inputs, 'show_index')
            multi_select = self.get_input_value(inputs, 'multi_select')
            track_usage = self.get_input_value(inputs, 'track_usage')
            history_key_format = self.get_input_value(inputs, 'history_key_format')
            history_file = self.get_input_value(inputs, 'history_file')

            # Validate track_usage requirements
            if track_usage and not history_key_format:
                raise ModuleExecutionError(
                    self.module_id,
                    "history_key_format is required when track_usage is True",
                    None
                )

            # Validate options
            if not options or len(options) == 0:
                raise ModuleExecutionError(
                    self.module_id,
                    "Options list cannot be empty",
                    None
                )

            # Check if options are objects (dicts) with id/label/description
            is_tabular = (
                len(options) > 0 and
                isinstance(options[0], dict) and
                'label' in options[0]
            )

            # Load usage history if tracking is enabled
            usage_history = {}
            if track_usage:
                # Determine history file path
                if not history_file:
                    # Use workflow's history folder
                    workflow_path = getattr(context, 'workflow_path', None)
                    if workflow_path:
                        history_file = os.path.join(workflow_path, 'history', 'option_usage.json')
                    else:
                        history_file = 'option_usage.json'

                usage_history = _load_usage_history(history_file)

                # Get module-specific history using step_id and module name
                step_id = getattr(context, 'step_id', 'unknown_step')
                module_name = getattr(context, 'current_module_name', self.module_id)

                # Build history path: step_id -> module_name -> option_key -> timestamp
                step_history = usage_history.get(step_id, {})
                module_history = step_history.get(module_name, {})

            # Display prompt
            context.logger.info(f"\n{prompt}")

            # Display options
            display_index = 1
            for i, option in enumerate(options):
                # Get last used time if tracking is enabled
                last_used_str = ""
                if track_usage:
                    option_key = _get_option_key(option, history_key_format, is_tabular)
                    last_used = module_history.get(option_key)
                    if last_used:
                        last_used_str = f" (last: {_get_time_ago(last_used)})"

                if is_tabular:
                    # Format tabular data nicely
                    label = option.get('label', '')
                    description = option.get('description', '')

                    # Skip empty options (used for hidden defaults)
                    if not label and not description:
                        continue

                    if show_index:
                        if description:
                            context.logger.info(f"  {display_index}. {label} - {description}{last_used_str}")
                        else:
                            context.logger.info(f"  {display_index}. {label}{last_used_str}")
                        display_index += 1
                    else:
                        if description:
                            context.logger.info(f"  - {label} - {description}{last_used_str}")
                        else:
                            context.logger.info(f"  - {label}{last_used_str}")
                else:
                    # Regular string options
                    if show_index:
                        context.logger.info(f"  {display_index}. {option}{last_used_str}")
                        display_index += 1
                    else:
                        context.logger.info(f"  - {option}{last_used_str}")

            # Build mapping from display index to actual index (for hidden options)
            # This needs to be done before building the input prompt
            index_map = {}
            display_idx = 1
            for actual_idx, option in enumerate(options):
                if is_tabular:
                    label = option.get('label', '')
                    description = option.get('description', '')
                    if not label and not description:
                        # Hidden option, skip in mapping
                        continue
                else:
                    # For non-tabular, all options are visible
                    pass
                index_map[display_idx] = actual_idx
                display_idx += 1

            visible_count = len(index_map)

            # Build input prompt
            # Check if default option is hidden (empty label/description for tabular)
            default_is_hidden = False
            if default is not None and 0 <= default < len(options):
                if is_tabular:
                    default_option = options[default]
                    if not default_option.get('label', '') and not default_option.get('description', ''):
                        default_is_hidden = True

            if multi_select:
                # Multi-select prompt
                input_prompt = f"Select option(s) (1-{visible_count}, space or comma-separated): "
            elif default is not None:
                if 0 <= default < len(options):
                    if default_is_hidden:
                        # Don't show default number for hidden options
                        input_prompt = f"Select option (1-{len(options)-1}): "
                    else:
                        input_prompt = f"Select option (1-{len(options)}) [{default + 1}]: "
                else:
                    context.logger.warning(f"Invalid default index {default}, ignoring")
                    default = None
                    input_prompt = f"Select option (1-{len(options)}): "
            else:
                input_prompt = f"Select option (1-{len(options)}): "

            # Multi-select or single-select logic
            selected_indices = []

            while True:
                try:
                    # Use router if available, otherwise fall back to input()
                    if hasattr(context, 'router') and context.router:
                        user_input = context.router.prompt(input_prompt).strip()
                    else:
                        user_input = input(input_prompt).strip()

                    # Use default if empty (only for single-select)
                    if not user_input and default is not None and not multi_select:
                        selected_indices = [default]
                        break

                    # Validate input
                    if not user_input:
                        context.logger.warning("Please select an option.")
                        continue

                    # Parse selection(s)
                    if multi_select:
                        # Parse comma or space-separated values
                        try:
                            # Split by comma first, then by space if no commas
                            if ',' in user_input:
                                selections = [s.strip() for s in user_input.split(',')]
                            else:
                                selections = user_input.split()

                            parsed_indices = []

                            for sel in selections:
                                selection_num = int(sel)
                                if 1 <= selection_num <= visible_count:
                                    # Map display index to actual index
                                    actual_idx = index_map.get(selection_num, selection_num - 1)
                                    parsed_indices.append(actual_idx)
                                else:
                                    context.logger.warning(f"Selection {selection_num} is out of range (1-{visible_count}).")
                                    parsed_indices = None
                                    break

                            if parsed_indices:
                                selected_indices = parsed_indices
                                break

                        except ValueError:
                            context.logger.warning(f"Invalid input. Please enter space or comma-separated numbers (e.g., 1 3 5 or 1,3,5).")
                    else:
                        # Single selection
                        try:
                            selection = int(user_input)
                            if 1 <= selection <= visible_count:
                                # Map display index to actual index
                                selected_index = index_map.get(selection, selection - 1)
                                selected_indices = [selected_index]
                                break
                            else:
                                context.logger.warning(f"Please enter a number between 1 and {visible_count}.")
                        except ValueError:
                            context.logger.warning(f"Invalid input. Please enter a number between 1 and {visible_count}.")

                except EOFError:
                    raise ModuleExecutionError(
                        self.module_id,
                        "Input stream closed",
                        None
                    )
                except KeyboardInterrupt:
                    raise ModuleExecutionError(
                        self.module_id,
                        "User interrupted selection",
                        None
                    )

            # Prepare return values
            if multi_select:
                # Handle multiple selections
                selected_items = [options[idx] for idx in selected_indices]
                selected_options_list = []
                values = []

                for item in selected_items:
                    if is_tabular:
                        value = item.get('label', str(item))
                        values.append(value)
                        description = item.get('description', '')
                        if description:
                            selected_options_list.append(f"{value} - {description}")
                        else:
                            selected_options_list.append(value)
                    else:
                        values.append(item)
                        selected_options_list.append(item)

                result = {
                    "value": ", ".join(values),
                    "selected_option": ", ".join(selected_options_list),
                    "index": selected_indices[0] if selected_indices else 0,
                    "selected_options": selected_items,
                    "retry_requested": False
                }

            else:
                # Handle single selection
                selected_index = selected_indices[0]
                selected_item = options[selected_index]

                if is_tabular:
                    # For tabular data, return the full object as selected_option for state mapping
                    # This allows workflows to access nested fields like duration_selection.video_duration
                    value = selected_item.get('label', str(selected_item))
                    option_id = selected_item.get('id', value)
                    # Return full object instead of just string description
                    selected_option = selected_item
                else:
                    # For string options, return as-is
                    value = selected_item
                    option_id = value
                    selected_option = selected_item

                # Check for special retry/jump behaviors based on option ID
                result = {
                    "value": value,
                    "selected_option": selected_option,
                    "index": selected_index,
                    "selected_options": [selected_item]
                }

                # Check if this option should trigger retry
                if option_id == "refine" or option_id == "retry":
                    result["retry_requested"] = True
                # Check if this option should trigger jump back
                elif isinstance(option_id, str) and option_id.startswith("restart_"):
                    result["jump_back_requested"] = True
                    result["jump_back_target"] = option_id
                else:
                    result["retry_requested"] = False

            # Save usage history if tracking is enabled
            if track_usage and history_file:
                step_id = getattr(context, 'step_id', 'unknown_step')
                module_name = getattr(context, 'current_module_name', self.module_id)
                now = datetime.now().isoformat()

                # Update history for each selected option
                if step_id not in usage_history:
                    usage_history[step_id] = {}
                if module_name not in usage_history[step_id]:
                    usage_history[step_id][module_name] = {}

                for idx in selected_indices:
                    option = options[idx]
                    option_key = _get_option_key(option, history_key_format, is_tabular)
                    usage_history[step_id][module_name][option_key] = now

                _save_usage_history(history_file, usage_history)
                context.logger.debug(f"Saved usage history for {len(selected_indices)} option(s)")

            return result

        except ModuleExecutionError:
            raise
        except Exception as e:
            raise ModuleExecutionError(
                self.module_id,
                f"Failed to get user selection: {str(e)}",
                e
            )
