"""
Select Model Groups Module - User selects which model groups to generate prompts for
"""

import os
import json
from datetime import datetime
from typing import Dict, Any, List, Optional
from engine.module_interface import (
    InteractiveModule, ModuleInput, ModuleOutput, ModuleExecutionError,
    InteractionType, InteractionRequest, InteractionResponse, SelectOption
)
import re

# Import shared utility functions from select_from_list
from .select_from_list import _get_time_ago, _load_usage_history, _save_usage_history


class SelectModelGroupsModule(InteractiveModule):
    """
    Module for user selection of model groups for prompt generation.
    Allows selecting multiple groups via comma or space-separated input (e.g., "1,2" or "1 2").

    Inputs:
        - model_groups: Dictionary of groups from step definition
        - default_groups: Comma-separated group keys to pre-select (optional)
        - previous_selection: Previous selection for retry (optional)

    Outputs:
        - selected_groups: Array of selected group keys
        - selected_models: Array of all models from selected groups
        - group_details: Full details of selected groups
        - model_count: Total number of models selected
    """

    @property
    def module_id(self) -> str:
        return "user.select_model_groups"

    @property
    def inputs(self) -> List[ModuleInput]:
        return [
            ModuleInput(
                name="model_groups",
                type="object",
                required=True,
                description="Model groups configuration from step definition"
            ),
            ModuleInput(
                name="default_groups",
                type="string",
                required=False,
                default="",
                description="Comma-separated default group keys (empty = no default)"
            ),
            ModuleInput(
                name="previous_selection",
                type="array",
                required=False,
                default=None,
                description="Previous selection for retry"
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
                description="Format string for option key (e.g., '{key}', '{label}'). Required if track_usage is True."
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
                name="selected_groups",
                type="array",
                description="Array of selected group keys"
            ),
            ModuleOutput(
                name="selected_models",
                type="array",
                description="Array of all model IDs from selected groups"
            ),
            ModuleOutput(
                name="group_details",
                type="object",
                description="Full details of selected groups"
            ),
            ModuleOutput(
                name="model_count",
                type="number",
                description="Total number of models selected"
            )
        ]

    def get_interaction_request(
        self,
        inputs: Dict[str, Any],
        context
    ) -> Optional[InteractionRequest]:
        """Build the interaction request for model group selection"""
        model_groups = self.get_input_value(inputs, 'model_groups')
        default_groups = self.get_input_value(inputs, 'default_groups')
        previous_selection = self.get_input_value(inputs, 'previous_selection')
        track_usage = self.get_input_value(inputs, 'track_usage')
        history_key_format = self.get_input_value(inputs, 'history_key_format')
        history_file = self.get_input_value(inputs, 'history_file')

        if not model_groups or len(model_groups) == 0:
            raise ModuleExecutionError(
                self.module_id,
                "No model groups defined in step configuration"
            )

        # Load usage history if tracking is enabled
        module_history = {}
        if track_usage:
            if not history_key_format:
                raise ModuleExecutionError(
                    self.module_id,
                    "history_key_format is required when track_usage is True",
                    None
                )

            # Determine history file path
            if not history_file:
                workflow_path = getattr(context, 'workflow_path', None)
                if workflow_path:
                    history_file = os.path.join(workflow_path, 'history', 'option_usage.json')
                else:
                    history_file = 'option_usage.json'

            usage_history = _load_usage_history(history_file)
            step_id = getattr(context, 'step_id', None)
            if step_id:
                module_name = getattr(context, 'current_module_name', self.module_id)
                step_history = usage_history.get(step_id, {})
                module_history = step_history.get(module_name, {})

        # Determine initial selection
        initial_selection = []
        if previous_selection and len(previous_selection) > 0:
            initial_selection = previous_selection
        elif default_groups and default_groups.strip():
            initial_selection = [g.strip() for g in default_groups.split(',') if g.strip()]

        # Build options from model groups
        group_keys = list(model_groups.keys())
        options = []

        for idx, group_key in enumerate(group_keys):
            group = model_groups[group_key]
            label = group.get('label', group_key)
            description = group.get('description', '')
            model_count = len(group.get('models', []))

            # Build description with model count
            full_description = f"{description} [{model_count} models]"

            # Add last used time if tracking is enabled
            if track_usage and history_key_format:
                option_key = history_key_format.replace('{key}', group_key).replace('{label}', label)
                last_used = module_history.get(option_key)
                if last_used:
                    full_description += f" (last: {_get_time_ago(last_used)})"

            options.append(SelectOption(
                id=group_key,
                label=label,
                description=full_description,
                metadata={
                    'key': group_key,
                    'model_count': model_count,
                    'is_selected': group_key in initial_selection
                }
            ))

        # Determine default selection indices
        default_indices = []
        for i, opt in enumerate(options):
            if opt.id in initial_selection:
                default_indices.append(i)

        return InteractionRequest(
            interaction_id=f"model_groups_{id(self)}",
            interaction_type=InteractionType.SELECT_FROM_LIST,
            title="Select Model Groups",
            prompt="Select model groups for prompt generation",
            description="Choose which model groups to generate prompts for",
            options=options,
            min_selections=1,
            max_selections=len(options),  # Allow selecting all
            allow_custom=False,
            default_selection=default_indices[0] if default_indices else None,
            context={
                'multi_select': True,
                'initial_selection': initial_selection,
                'group_keys': group_keys
            }
        )

    def execute_with_response(
        self,
        inputs: Dict[str, Any],
        context,
        response: InteractionResponse
    ) -> Dict[str, Any]:
        """Process the user's selection and return results"""
        model_groups = self.get_input_value(inputs, 'model_groups')
        track_usage = self.get_input_value(inputs, 'track_usage')
        history_key_format = self.get_input_value(inputs, 'history_key_format')
        history_file = self.get_input_value(inputs, 'history_file')

        # Get selected group keys from response
        selected_groups = []

        # Handle selected_options (preferred for multi-select)
        if response.selected_options:
            for opt in response.selected_options:
                if isinstance(opt, dict):
                    selected_groups.append(opt.get('id', ''))
                elif hasattr(opt, 'id'):
                    selected_groups.append(opt.id)

        # Fallback to selected_indices
        if not selected_groups and response.selected_indices:
            group_keys = list(model_groups.keys())
            for idx in response.selected_indices:
                if 0 <= idx < len(group_keys):
                    selected_groups.append(group_keys[idx])

        # Validate we have at least one selection
        if not selected_groups:
            raise ModuleExecutionError(
                self.module_id,
                "No model groups selected. Please select at least one group."
            )

        # Build results
        selected_models = []
        group_details = {}

        for group_key in selected_groups:
            if group_key in model_groups:
                group = model_groups[group_key]
                selected_models.extend(group.get('models', []))
                group_details[group_key] = group

        context.logger.info(
            f"User selected {len(selected_groups)} groups: {', '.join(selected_groups)} "
            f"({len(selected_models)} models total)"
        )

        # Save usage history if tracking is enabled
        if track_usage and history_key_format:
            # Determine history file path
            if not history_file:
                workflow_path = getattr(context, 'workflow_path', None)
                if workflow_path:
                    history_file = os.path.join(workflow_path, 'history', 'option_usage.json')
                else:
                    history_file = 'option_usage.json'

            step_id = getattr(context, 'step_id', None)
            if step_id:
                module_name = getattr(context, 'current_module_name', self.module_id)
                now = datetime.now().isoformat()

                usage_history = _load_usage_history(history_file)

                if step_id not in usage_history:
                    usage_history[step_id] = {}
                if module_name not in usage_history[step_id]:
                    usage_history[step_id][module_name] = {}

                for group_key in selected_groups:
                    group = model_groups.get(group_key, {})
                    label = group.get('label', group_key)
                    option_key = history_key_format.replace('{key}', group_key).replace('{label}', label)
                    usage_history[step_id][module_name][option_key] = now

                _save_usage_history(history_file, usage_history)
                context.logger.debug(f"Saved usage history for {len(selected_groups)} group(s)")

        return {
            "selected_groups": selected_groups,
            "selected_models": selected_models,
            "group_details": group_details,
            "model_count": len(selected_models)
        }
