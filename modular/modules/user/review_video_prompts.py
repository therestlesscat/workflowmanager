"""
Review Video Prompts Module - Display and review video generation prompts
"""

import json
from typing import Dict, Any, List, Optional
from engine.module_interface import (
    InteractiveModule, ModuleInput, ModuleOutput, ModuleExecutionError,
    InteractionType, InteractionRequest, InteractionResponse, SelectOption
)


class ReviewVideoPromptsModule(InteractiveModule):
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
            ),
            ModuleInput(
                name="display_config",
                type="object",
                required=False,
                default={},
                description="Display configuration: group_separator, item_separator, colors"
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

    def _parse_prompts(self, prompts_data: Any) -> Dict:
        """Parse prompts from various input formats"""
        if prompts_data is None:
            raise ModuleExecutionError(
                self.module_id,
                "Prompts data is None - check that the previous module output is being passed correctly",
                None
            )

        if isinstance(prompts_data, str):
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
            return prompts_data['prompts']
        return prompts_data

    def _get_groups(self, prompts: Dict, groups_input: Optional[Dict]) -> Dict:
        """Get group definitions from input or auto-discover"""
        if groups_input:
            return groups_input

        # Auto-discover groups from prompts data
        groups = {}
        for key in prompts.keys():
            if isinstance(prompts[key], dict) and 'prompt' in prompts[key]:
                label = key.replace('_', ' ').title()
                groups[key] = label
        return groups

    def get_interaction_request(
        self,
        inputs: Dict[str, Any],
        context
    ) -> Optional[InteractionRequest]:
        """Build the interaction request for prompt review"""
        prompts_data = inputs['prompts']
        prompts = self._parse_prompts(prompts_data)
        groups_input = self.get_input_value(inputs, 'groups')
        groups = self._get_groups(prompts, groups_input)
        jump_back_options = self.get_input_value(inputs, 'jump_back_options') or {}

        group_names = list(groups.keys())

        # Build options for selection
        options = []

        # Option to accept all
        options.append(SelectOption(
            id="accept",
            label="Accept All",
            description="Accept all prompts and continue",
            metadata={'action': 'accept'}
        ))

        # Option to retry all
        options.append(SelectOption(
            id="retry_all",
            label="Regenerate All",
            description="Retry generation for all groups",
            metadata={'action': 'retry_all', 'groups': group_names}
        ))

        # Options to retry individual groups
        for idx, (group_key, group_label) in enumerate(groups.items(), 1):
            options.append(SelectOption(
                id=f"retry_{group_key}",
                label=f"Regenerate {group_label}",
                description=f"Retry generation for {group_label} only",
                metadata={'action': 'retry_group', 'group': group_key}
            ))

        # Jump back options
        extra_options = []
        for jump_id, jump_config in jump_back_options.items():
            description = jump_config.get('description', jump_id) if isinstance(jump_config, dict) else jump_config
            extra_options.append(SelectOption(
                id=f"jump_{jump_id}",
                label=f"Go to: {description}",
                description=f"Jump back to {description}",
                metadata={'action': 'jump_back', 'target': jump_id}
            ))

        # Build display data for the prompts (so TUI can render them)
        display_data = {
            'prompts': prompts,
            'groups': groups
        }

        return InteractionRequest(
            interaction_id=f"review_prompts_{id(self)}",
            interaction_type=InteractionType.REVIEW_GROUPED,
            title="Review Video Prompts",
            prompt="Review the generated prompts and choose an action",
            description="Accept all prompts, regenerate specific groups, or jump back",
            options=options,
            min_selections=1,
            max_selections=1,
            allow_custom=False,
            extra_options=extra_options,
            display_data=display_data,
            context={
                'group_names': group_names,
                'groups': groups
            }
        )

    def execute_with_response(
        self,
        inputs: Dict[str, Any],
        context,
        response: InteractionResponse
    ) -> Dict[str, Any]:
        """Process the user's selection and return results"""
        prompts_data = inputs['prompts']
        prompts = self._parse_prompts(prompts_data)
        groups_input = self.get_input_value(inputs, 'groups')
        groups = self._get_groups(prompts, groups_input)
        group_names = list(groups.keys())

        # Store groups for retry logic
        context.state.set('_current_groups', group_names)

        # Default result
        result = {
            "accepted": True,
            "retry_requested": False,
            "retry_groups": [],
            "jump_back_requested": False,
            "jump_back_target": ""
        }

        # Get selected option
        if response.selected_options:
            opt = response.selected_options[0]
            metadata = opt.get('metadata', {}) if isinstance(opt, dict) else getattr(opt, 'metadata', {})
            action = metadata.get('action', 'accept')

            if action == 'accept':
                result["accepted"] = True
            elif action == 'retry_all':
                result["accepted"] = False
                result["retry_requested"] = True
                result["retry_groups"] = group_names
            elif action == 'retry_group':
                result["accepted"] = False
                result["retry_requested"] = True
                result["retry_groups"] = [metadata.get('group')]
            elif action == 'jump_back':
                result["accepted"] = False
                result["jump_back_requested"] = True
                result["jump_back_target"] = metadata.get('target', '')

        return result
