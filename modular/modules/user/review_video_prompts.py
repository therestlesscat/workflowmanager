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
                name="title",
                type="string",
                required=False,
                default="Generated Video Prompts",
                description="Display title"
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

            # Define groups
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

                group_data = prompts_data.get(group_key, {})
                if group_data:
                    for key, value in group_data.items():
                        context.logger.info(f"\n{key.replace('_', ' ').title()}:")
                        context.logger.info("-" * 40)
                        # Display with line breaks for readability
                        if value:
                            for line in str(value).split('\n'):
                                context.logger.info(line)
                            context.logger.info(f"\n(Length: {len(str(value))} characters)")

            # Get user selection
            context.logger.info("")
            context.logger.info("=" * 80)
            context.logger.info("Enter group number(s) to regenerate (e.g., '1' or '1,2'), 'r' for all, or press Enter to accept:")
            context.logger.info("=" * 80)

            # Use router if available, otherwise fall back to input()
            if hasattr(context, "router") and context.router:
                selection = context.router.prompt("> ").strip().lower()
            else:
                selection = input("> ").strip().lower()

            # Store all available groups for retry logic to use
            context.state.set('_all_video_groups', group_names)

            if not selection:
                # Accept all
                return {"accepted": True, "retry_requested": False, "retry_groups": []}

            if selection == 'r':
                # Retry all groups
                return {"accepted": False, "retry_requested": True, "retry_groups": group_names}

            # Parse group numbers
            try:
                selected_indices = [int(x.strip()) for x in selection.split(',')]
                retry_groups = []
                for idx in selected_indices:
                    if 1 <= idx <= len(group_names):
                        retry_groups.append(group_names[idx - 1])

                if retry_groups:
                    return {"accepted": False, "retry_requested": True, "retry_groups": retry_groups}
                else:
                    return {"accepted": True, "retry_requested": False, "retry_groups": []}
            except ValueError:
                return {"accepted": True, "retry_requested": False, "retry_groups": []}

        except Exception as e:
            raise ModuleExecutionError(
                self.module_id,
                f"Failed to review video prompts: {str(e)}",
                e
            )
