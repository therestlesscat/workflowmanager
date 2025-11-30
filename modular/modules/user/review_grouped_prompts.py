"""
Review Grouped Prompts Module - Display prompts in groups and allow group-specific retry
"""

from typing import Dict, Any, List, Optional
from engine.module_interface import (
    InteractiveModule, ModuleInput, ModuleOutput, ModuleExecutionError,
    InteractionType, InteractionRequest, InteractionResponse, SelectOption
)


class ReviewGroupedPromptsModule(InteractiveModule):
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
                name="retry_feedback",
                type="string",
                description="User feedback for retry"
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

        # Validate inputs
        if groups is None:
            raise ModuleExecutionError(
                self.module_id,
                "Groups data is None - build_review_groups may have failed",
                None
            )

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
        groups = inputs.get('groups')

        # Validate groups
        if groups is None:
            raise ModuleExecutionError(
                self.module_id,
                "Groups data is None - inputs may not have been properly resolved",
                None
            )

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
                "retry_feedback": "",
                "jump_back_requested": True,
                "jump_back_target": response.jump_back_target
            }

        # Check for retry
        if response.retry_requested:
            # Get feedback from response (could be in retry_feedback or custom_value)
            feedback = response.retry_feedback or response.custom_value or ""
            return {
                "accepted": False,
                "retry_requested": True,
                "retry_groups": response.retry_groups if response.retry_groups else group_names,
                "retry_feedback": feedback,
                "jump_back_requested": False,
                "jump_back_target": ""
            }

        # Accepted
        if response.value == "accepted":
            return {
                "accepted": True,
                "retry_requested": False,
                "retry_groups": [],
                "retry_feedback": "",
                "jump_back_requested": False,
                "jump_back_target": ""
            }

        # Default to accepted
        return {
            "accepted": True,
            "retry_requested": False,
            "retry_groups": [],
            "retry_feedback": "",
            "jump_back_requested": False,
            "jump_back_target": ""
        }
