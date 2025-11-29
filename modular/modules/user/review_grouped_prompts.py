"""
Review Grouped Prompts Module - Display prompts in groups and allow group-specific retry
"""

from typing import Dict, Any, List, Optional
from engine.module_interface import (
    Module, ModuleInput, ModuleOutput, ModuleExecutionError,
    InteractionType, InteractionRequest, InteractionResponse, SelectOption
)


class ReviewGroupedPromptsModule(Module):
    """
    Module for reviewing prompts organized in groups with retry capability.

    Displays prompts grouped by category and allows user to:
    - Accept all prompts (press Enter)
    - Select specific groups to regenerate with feedback

    Inputs:
        - prompts: Object containing all prompts
        - groups: Group definitions (e.g., {"sora": ["SORA_1_A", "SORA_2_A"], ...})
        - title: Display title (optional)

    Outputs:
        - accepted: Boolean indicating if all prompts were accepted
        - retry_requested: Boolean indicating if retry was requested
        - retry_groups: Array of group names to retry (e.g., ["sora", "leonardo"])
    """

    @property
    def module_id(self) -> str:
        return "user.review_grouped_prompts"

    @property
    def inputs(self) -> List[ModuleInput]:
        return [
            ModuleInput(
                name="prompts",
                type="object",
                required=True,
                description="Object containing all prompts"
            ),
            ModuleInput(
                name="groups",
                type="object",
                required=True,
                description="Group definitions mapping group names to prompt keys"
            ),
            ModuleInput(
                name="title",
                type="string",
                required=False,
                default="Review Generated Prompts",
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
                description="True if all prompts were accepted"
            ),
            ModuleOutput(
                name="retry_requested",
                type="boolean",
                description="True if retry was requested"
            ),
            ModuleOutput(
                name="retry_groups",
                type="array",
                description="Array of group names to retry"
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
        """Build the interaction request for reviewing grouped prompts"""
        import json as json_module

        prompts_data = inputs['prompts']
        groups = inputs['groups']
        title = self.get_input_value(inputs, 'title')
        jump_back_options = self.get_input_value(inputs, 'jump_back_options')

        # Handle different data structures
        if prompts_data is None:
            raise ModuleExecutionError(
                self.module_id,
                "Prompts data is None",
                None
            )

        if isinstance(prompts_data, dict) and 'prompts' in prompts_data:
            prompts = prompts_data['prompts']
        elif isinstance(prompts_data, str):
            try:
                parsed = json_module.loads(prompts_data)
                prompts = parsed.get('prompts', parsed)
            except json_module.JSONDecodeError:
                raise ModuleExecutionError(
                    self.module_id,
                    "Failed to parse prompts JSON string",
                    None
                )
        else:
            prompts = prompts_data

        # Build groups data for display
        groups_display = {}
        group_names = list(groups.keys())

        for group_name, prompt_keys in groups.items():
            group_content = {}
            for key in prompt_keys:
                if prompts and key in prompts:
                    group_content[key] = prompts[key]
            groups_display[group_name] = group_content

        # Build extra options for jump back
        extra_opts = []
        if jump_back_options:
            for jump_id, jump_config in jump_back_options.items():
                extra_opts.append(SelectOption(
                    id=jump_id,
                    label=jump_config.get('description', jump_id),
                    description="",
                    metadata=jump_config
                ))

        return InteractionRequest(
            interaction_type=InteractionType.REVIEW_GROUPED,
            interaction_id=f"review_grouped_{id(self)}",
            title=title,
            prompt="Review the generated prompts",
            groups=groups_display,
            display_data={
                "group_names": group_names,
                "prompts": prompts
            },
            extra_options=extra_opts,
            context={
                "module_id": self.module_id
            }
        )

    def execute_with_response(
        self,
        inputs: Dict[str, Any],
        context,
        response: InteractionResponse
    ) -> Dict[str, Any]:
        """Execute with the user's review response"""
        groups = inputs['groups']
        group_names = list(groups.keys())

        # Store groups for retry logic
        context.state.set('_current_groups', group_names)

        if response.cancelled:
            raise ModuleExecutionError(
                self.module_id,
                "User cancelled review",
                None
            )

        # Check for jump back
        if response.jump_back_requested:
            return {
                "accepted": False,
                "retry_requested": False,
                "retry_groups": [],
                "jump_back_requested": True,
                "jump_back_target": response.jump_back_target
            }

        # Check for retry
        if response.retry_requested:
            return {
                "accepted": False,
                "retry_requested": True,
                "retry_groups": response.retry_groups if response.retry_groups else group_names,
                "jump_back_requested": False,
                "jump_back_target": ""
            }

        # Accepted
        if response.value == "accepted":
            return {
                "accepted": True,
                "retry_requested": False,
                "retry_groups": [],
                "jump_back_requested": False,
                "jump_back_target": ""
            }

        # Default to accepted
        return {
            "accepted": True,
            "retry_requested": False,
            "retry_groups": [],
            "jump_back_requested": False,
            "jump_back_target": ""
        }

    def execute(self, inputs: Dict[str, Any], context) -> Dict[str, Any]:
        """Execute grouped prompts review"""
        try:
            prompts_data = inputs['prompts']
            groups = inputs['groups']
            title = self.get_input_value(inputs, 'title')
            jump_back_options = self.get_input_value(inputs, 'jump_back_options')

            # Handle different data structures
            if prompts_data is None:
                raise ModuleExecutionError(
                    self.module_id,
                    "Prompts data is None - check that the previous module output is being passed correctly",
                    None
                )

            # If prompts_data has a 'prompts' key, extract it
            if isinstance(prompts_data, dict) and 'prompts' in prompts_data:
                prompts = prompts_data['prompts']
            elif isinstance(prompts_data, str):
                # Try to parse JSON string
                import json
                try:
                    parsed = json.loads(prompts_data)
                    prompts = parsed.get('prompts', parsed)
                except json.JSONDecodeError:
                    raise ModuleExecutionError(
                        self.module_id,
                        "Failed to parse prompts JSON string",
                        None
                    )
            else:
                prompts = prompts_data

            # Display title
            context.logger.info("")
            context.logger.info("=" * 80)
            context.logger.info(title)
            context.logger.info("=" * 80)

            # Display prompts grouped
            group_names = []
            for idx, (group_name, prompt_keys) in enumerate(groups.items(), 1):
                group_names.append(group_name)

                context.logger.info("")
                context.logger.info(f"{idx}. {group_name.upper()} GROUP")
                context.logger.info("-" * 40)

                for key in prompt_keys:
                    if prompts and key in prompts:
                        context.logger.info(f"\n{key}:")
                        context.logger.info("-" * 40)
                        # Show full prompt with line breaks for readability
                        prompt_text = prompts[key]
                        # Split into lines for better readability
                        for line in prompt_text.split('\n'):
                            context.logger.info(line)
                        context.logger.info(f"\n(Length: {len(prompt_text)} characters)")
                        context.logger.info("")

            # Ask for action
            context.logger.info("")
            context.logger.info("=" * 80)
            context.logger.info("Options:")
            for idx, group_name in enumerate(group_names, 1):
                context.logger.info(f"  {idx}. Regenerate {group_name.upper()} group")

            # Display jump back options if available
            option_map = {}  # Map option numbers to jump_back IDs
            if jump_back_options:
                next_option_num = len(group_names) + 1
                for jump_id, jump_config in jump_back_options.items():
                    description = jump_config.get('description', jump_id)
                    context.logger.info(f"  {next_option_num}. {description}")
                    option_map[str(next_option_num)] = jump_id
                    next_option_num += 1

            context.logger.info("")
            context.logger.info("Press Enter to accept all prompts")
            context.logger.info("Or enter group numbers to regenerate (comma-separated, e.g., '1,3')")
            context.logger.info("Or enter 'r' to regenerate all")

            # Use router if available, otherwise fall back to input()
            if hasattr(context, "router") and context.router:
                selection = context.router.prompt("> ")
            else:
                selection = input("> ")

            # Store all available groups for retry logic to use (generic key)
            context.state.set('_current_groups', group_names)

            # Handle input
            if not selection:
                # Accept all
                context.logger.info("All prompts accepted")
                return {
                    "accepted": True,
                    "retry_requested": False,
                    "retry_groups": [],
                    "jump_back_requested": False,
                    "jump_back_target": ""
                }

            # Check for jump back option selection
            if jump_back_options and selection.strip() in option_map:
                jump_target = option_map[selection.strip()]
                return {
                    "accepted": False,
                    "retry_requested": False,
                    "retry_groups": [],
                    "jump_back_requested": True,
                    "jump_back_target": jump_target
                }

            if selection == 'r':
                # Retry all groups
                context.logger.info("Retry requested for all groups")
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
                    else:
                        context.logger.warning(f"Invalid group number: {idx}")

                if retry_groups:
                    context.logger.info(f"Retry requested for groups: {', '.join([g.upper() for g in retry_groups])}")
                    return {
                        "accepted": False,
                        "retry_requested": True,
                        "retry_groups": retry_groups,
                        "jump_back_requested": False,
                        "jump_back_target": ""
                    }
                else:
                    context.logger.warning("No valid groups selected, accepting all")
                    return {
                        "accepted": True,
                        "retry_requested": False,
                        "retry_groups": [],
                        "jump_back_requested": False,
                        "jump_back_target": ""
                    }

            except ValueError:
                context.logger.warning("Invalid input format, accepting all")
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
                f"Failed to review grouped prompts: {str(e)}",
                e
            )
