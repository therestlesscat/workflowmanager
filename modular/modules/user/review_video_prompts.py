"""
Review Video Prompts Module - Display and review video generation prompts
"""

from typing import Dict, Any, List
from engine.module_interface import Module, ModuleInput, ModuleOutput, ModuleExecutionError


class ReviewVideoPromptsModule(Module):
    """
    Module for reviewing generated video prompts.

    Displays Motion 2.0 and Midjourney Animate prompts and allows user to accept or retry.

    Inputs:
        - prompts: Video prompts data containing motion_2_0 and midjourney_animate
        - title: Display title (optional)

    Outputs:
        - accepted: Boolean indicating if prompts were accepted
        - retry_requested: Boolean indicating if retry was requested
    """

    @property
    def module_id(self) -> str:
        return "user.review_video_prompts"

    @property
    def inputs(self) -> List[ModuleInput]:
        return [
            ModuleInput(
                name="prompts",
                type="object",
                required=True,
                description="Video prompts data"
            ),
            ModuleInput(
                name="groups",
                type="object",
                required=False,
                default=None,
                description="Group definitions (keys map to labels). If not provided, defaults to all groups."
            ),
            ModuleInput(
                name="title",
                type="string",
                required=False,
                default="Generated Video Prompts",
                description="Display title"
            ),
            ModuleInput(
                name="jump_back_options",
                type="object",
                required=False,
                default={},
                description="Jump back options for navigation"
            )
        ]

    @property
    def outputs(self) -> List[ModuleOutput]:
        return [
            ModuleOutput(
                name="accepted",
                type="boolean",
                description="Whether prompts were accepted"
            ),
            ModuleOutput(
                name="retry_requested",
                type="boolean",
                description="Whether retry was requested"
            ),
            ModuleOutput(
                name="retry_groups",
                type="array",
                description="List of group keys to retry"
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
        """Execute video prompts review"""
        try:
            prompts_data = inputs['prompts']
            title = self.get_input_value(inputs, 'title')

            if prompts_data is None:
                raise ModuleExecutionError(
                    self.module_id,
                    "Prompts data is None - check that the previous module output is being passed correctly",
                    None
                )

            # Parse prompts if it's a JSON string
            if isinstance(prompts_data, str):
                import json
                try:
                    prompts_data = json.loads(prompts_data)
                except json.JSONDecodeError:
                    raise ModuleExecutionError(
                        self.module_id,
                        "Failed to parse prompts JSON string",
                        None
                    )

            # Extract prompts if nested under 'prompts' key
            if isinstance(prompts_data, dict) and 'prompts' in prompts_data:
                prompts = prompts_data['prompts']
            else:
                prompts = prompts_data

            # Get groups from input or use default
            groups_input = self.get_input_value(inputs, 'groups')
            if groups_input:
                # Groups provided - these are the selected groups
                # Format: {"motion_2_0": "Motion 2.0", "midjourney_animate": "Midjourney Animate"}
                groups = groups_input
            else:
                # Default to all groups if not provided
                groups = {
                    'motion_2_0': 'Motion 2.0',
                    'midjourney_animate': 'Midjourney Animate'
                }

            # Display prompts grouped
            group_names = []
            for idx, (group_key, group_label) in enumerate(groups.items(), 1):
                group_names.append(group_key)
                context.logger.info(f"\n{idx}. {group_label.upper()} PROMPTS")
                context.logger.info("-" * 80)

                group_data = prompts.get(group_key, {})
                if group_data:
                    for key, value in group_data.items():
                        context.logger.info(f"\n{key.replace('_', ' ').title()}:")
                        context.logger.info("-" * 40)
                        # Display with line breaks for readability
                        if value:
                            for line in str(value).split('\n'):
                                context.logger.info(line)
                            context.logger.info(f"\n(Length: {len(str(value))} characters)")

            # Get jump_back_options
            jump_back_options = self.get_input_value(inputs, 'jump_back_options')

            # Get user selection
            context.logger.info("")
            context.logger.info("=" * 80)
            context.logger.info("Options:")
            context.logger.info("  - Enter group number(s) to regenerate (e.g., '1' or '1,2')")
            context.logger.info("  - Enter 'r' to regenerate all")

            # Display jump back options if available
            if jump_back_options:
                next_option_num = len(group_names) + 1
                option_map = {}  # Map option numbers to jump_back IDs
                for jump_id, jump_config in jump_back_options.items():
                    description = jump_config.get('description', jump_id)
                    context.logger.info(f"  - Enter '{next_option_num}' to {description}")
                    option_map[str(next_option_num)] = jump_id
                    next_option_num += 1

            context.logger.info("  - Press Enter to accept all")
            context.logger.info("=" * 80)

            # Use router if available, otherwise fall back to input()
            if hasattr(context, "router") and context.router:
                selection = context.router.prompt("> ").strip()
            else:
                selection = input("> ").strip()

            # Store all available groups for retry logic to use
            context.state.set('_all_video_groups', group_names)

            if not selection:
                # Accept all
                return {
                    "accepted": True,
                    "retry_requested": False,
                    "retry_groups": [],
                    "jump_back_requested": False,
                    "jump_back_target": ""
                }

            # Check for jump back option selection
            if jump_back_options and selection in option_map:
                jump_target = option_map[selection]
                return {
                    "accepted": False,
                    "retry_requested": False,
                    "retry_groups": [],
                    "jump_back_requested": True,
                    "jump_back_target": jump_target
                }

            selection_lower = selection.lower()

            if selection_lower == 'r':
                # Retry all groups
                return {
                    "accepted": False,
                    "retry_requested": True,
                    "retry_groups": group_names,
                    "jump_back_requested": False,
                    "jump_back_target": ""
                }

            # Parse group numbers
            try:
                selected_indices = [int(x.strip()) for x in selection.split(',')]
                retry_groups = []
                for idx in selected_indices:
                    if 1 <= idx <= len(group_names):
                        retry_groups.append(group_names[idx - 1])

                if retry_groups:
                    return {
                        "accepted": False,
                        "retry_requested": True,
                        "retry_groups": retry_groups,
                        "jump_back_requested": False,
                        "jump_back_target": ""
                    }
                else:
                    return {
                        "accepted": True,
                        "retry_requested": False,
                        "retry_groups": [],
                        "jump_back_requested": False,
                        "jump_back_target": ""
                    }
            except ValueError:
                return {
                    "accepted": True,
                    "retry_requested": False,
                    "retry_groups": [],
                    "jump_back_requested": False,
                    "jump_back_target": ""
                }

        except Exception as e:
            raise ModuleExecutionError(
                self.module_id,
                f"Failed to review video prompts: {str(e)}",
                e
            )
