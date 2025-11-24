"""
Select Model Groups Module - User selects which model groups to generate prompts for
"""

from typing import Dict, Any, List
from engine.module_interface import Module, ModuleInput, ModuleOutput, ModuleExecutionError
import re


class SelectModelGroupsModule(Module):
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

    def execute(self, inputs: Dict[str, Any], context) -> Dict[str, Any]:
        """Execute group selection"""
        try:
            model_groups = self.get_input_value(inputs, 'model_groups')
            default_groups = self.get_input_value(inputs, 'default_groups')
            previous_selection = self.get_input_value(inputs, 'previous_selection')

            if not model_groups or len(model_groups) == 0:
                raise ModuleExecutionError(
                    self.module_id,
                    "No model groups defined in step configuration"
                )

            # Build numbered list of groups
            group_keys = list(model_groups.keys())
            group_list = []

            for idx, group_key in enumerate(group_keys, start=1):
                group = model_groups[group_key]
                label = group.get('label', group_key)
                description = group.get('description', '')
                model_count = len(group.get('models', []))

                group_list.append({
                    'index': idx,
                    'key': group_key,
                    'label': label,
                    'description': description,
                    'model_count': model_count
                })

            # Determine initial selection
            initial_selection = []
            if previous_selection and len(previous_selection) > 0:
                # Use previous selection on retry
                initial_selection = previous_selection
                context.logger.info(f"Using previous selection: {', '.join(initial_selection)}")
            elif default_groups and default_groups.strip():
                # Use default groups
                initial_selection = [g.strip() for g in default_groups.split(',') if g.strip()]
                context.logger.info(f"Using default groups: {', '.join(initial_selection)}")

            # Display groups to user
            print("\nSelect model groups for prompt generation (enter numbers separated by commas or spaces):")
            print()

            for item in group_list:
                marker = "[x]" if item['key'] in initial_selection else "[ ]"
                print(f"{marker} {item['index']}. {item['label']} - {item['description']} [{item['model_count']} models]")

            print()

            # Get user input
            while True:
                if initial_selection:
                    # Show current selection
                    initial_indices = [str(i['index']) for i in group_list if i['key'] in initial_selection]
                    prompt_text = f"Current selection: {','.join(initial_indices)}. Press Enter to confirm, or enter new selection: "
                else:
                    prompt_text = "Enter selection (e.g., 1,2 or 1 2): "

                user_input = input(prompt_text).strip()

                # If empty and we have initial selection, use it
                if not user_input and initial_selection:
                    selected_indices = [i['index'] for i in group_list if i['key'] in initial_selection]
                    break

                # Parse input (support comma or space separated)
                user_input = re.sub(r'[,\s]+', ',', user_input)  # Normalize separators to comma
                parts = user_input.split(',')

                try:
                    selected_indices = [int(p.strip()) for p in parts if p.strip()]

                    # Validate indices
                    if not selected_indices:
                        print("Error: You must select at least one group. Please try again.")
                        continue

                    if any(idx < 1 or idx > len(group_list) for idx in selected_indices):
                        print(f"Error: Invalid selection. Please enter numbers between 1 and {len(group_list)}.")
                        continue

                    # Valid selection
                    break

                except ValueError:
                    print("Error: Invalid input. Please enter numbers separated by commas or spaces (e.g., 1,2 or 1 2).")
                    continue

            # Build results
            selected_groups = []
            selected_models = []
            group_details = {}

            for idx in selected_indices:
                item = group_list[idx - 1]  # Convert to 0-based
                group_key = item['key']
                group = model_groups[group_key]

                selected_groups.append(group_key)
                selected_models.extend(group.get('models', []))
                group_details[group_key] = group

            # Display confirmation
            print(f"\nSelected: {', '.join([item['label'] for item in group_list if item['key'] in selected_groups])}")
            print(f"Total models: {len(selected_models)}")
            print()

            context.logger.info(
                f"User selected {len(selected_groups)} groups: {', '.join(selected_groups)} "
                f"({len(selected_models)} models total)"
            )

            return {
                "selected_groups": selected_groups,
                "selected_models": selected_models,
                "group_details": group_details,
                "model_count": len(selected_models)
            }

        except Exception as e:
            raise ModuleExecutionError(
                self.module_id,
                f"Model group selection failed: {str(e)}",
                e
            )
