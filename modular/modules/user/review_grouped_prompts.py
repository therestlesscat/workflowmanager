"""
Review Grouped Prompts Module - Display prompts in groups and allow group-specific retry
"""

from typing import Dict, Any, List
from engine.module_interface import Module, ModuleInput, ModuleOutput, ModuleExecutionError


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
            )
        ]

    def execute(self, inputs: Dict[str, Any], context) -> Dict[str, Any]:
        """Execute grouped prompts review"""
        try:
            prompts_data = inputs['prompts']
            groups = inputs['groups']
            title = self.get_input_value(inputs, 'title')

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
            context.logger.info("")
            context.logger.info("Press Enter to accept all prompts")
            context.logger.info("Or enter group numbers to regenerate (comma-separated, e.g., '1,3')")
            context.logger.info("Or enter 'r' to regenerate all")

            # Use router if available, otherwise fall back to input()
            if hasattr(context, "router") and context.router:
                selection = context.router.prompt("> ")
            else:
                selection = input("> ")

            # Store all available groups for retry logic to use
            context.state.set('_all_prompt_groups', group_names)

            # Handle input
            if not selection:
                # Accept all
                context.logger.info("All prompts accepted")
                return {
                    "accepted": True,
                    "retry_requested": False,
                    "retry_groups": []
                }

            if selection == 'r':
                # Retry all groups
                context.logger.info("Retry requested for all groups")
                return {
                    "accepted": False,
                    "retry_requested": True,
                    "retry_groups": group_names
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
                        "retry_groups": retry_groups
                    }
                else:
                    context.logger.warning("No valid groups selected, accepting all")
                    return {
                        "accepted": True,
                        "retry_requested": False,
                        "retry_groups": []
                    }

            except ValueError:
                context.logger.warning("Invalid input format, accepting all")
                return {
                    "accepted": True,
                    "retry_requested": False,
                    "retry_groups": []
                }

        except Exception as e:
            raise ModuleExecutionError(
                self.module_id,
                f"Failed to review grouped prompts: {str(e)}",
                e
            )
