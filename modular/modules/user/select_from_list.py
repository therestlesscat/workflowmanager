"""
Select From List Module - User selects from a list of options
"""

from typing import Dict, Any, List
from engine.module_interface import Module, ModuleInput, ModuleOutput, ModuleExecutionError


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

            # Display prompt
            context.logger.info(f"\n{prompt}")

            # Display options
            display_index = 1
            for i, option in enumerate(options):
                if is_tabular:
                    # Format tabular data nicely
                    label = option.get('label', '')
                    description = option.get('description', '')

                    # Skip empty options (used for hidden defaults)
                    if not label and not description:
                        continue

                    if show_index:
                        if description:
                            context.logger.info(f"  {display_index}. {label} - {description}")
                        else:
                            context.logger.info(f"  {display_index}. {label}")
                        display_index += 1
                    else:
                        if description:
                            context.logger.info(f"  - {label} - {description}")
                        else:
                            context.logger.info(f"  - {label}")
                else:
                    # Regular string options
                    if show_index:
                        context.logger.info(f"  {display_index}. {option}")
                        display_index += 1
                    else:
                        context.logger.info(f"  - {option}")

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

            return result

        except ModuleExecutionError:
            raise
        except Exception as e:
            raise ModuleExecutionError(
                self.module_id,
                f"Failed to get user selection: {str(e)}",
                e
            )
