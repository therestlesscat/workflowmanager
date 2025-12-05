"""
Build Grouped Prompt Module - Dynamically builds system prompt from selected groups
"""

from typing import Dict, Any, List
from engine.module_interface import ExecutableModule, ModuleInput, ModuleOutput, ModuleExecutionError
import os


class BuildGroupedPromptModule(ExecutableModule):
    """
    Module for building dynamic system prompts by merging group-specific instructions.

    Reads shared instructions and appends instructions for each selected group.

    Inputs:
        - shared_instructions_path: Path to shared instructions file (relative to workflow dir)
        - group_details: Group details from select_model_groups module
        - selected_groups: Array of selected group keys

    Outputs:
        - merged_prompt: Combined prompt with shared + selected group instructions
    """

    @property
    def module_id(self) -> str:
        return "prompt.build_grouped_prompt"

    @property
    def inputs(self) -> List[ModuleInput]:
        return [
            ModuleInput(
                name="shared_instructions_path",
                type="string",
                required=True,
                description="Path to shared instructions file (relative to workflow dir)"
            ),
            ModuleInput(
                name="data",
                type="object",
                required=False,
                description="Raw data object containing groups (preferred with selected_indices)"
            ),
            ModuleInput(
                name="selected_indices",
                type="array",
                required=False,
                description="Array of selected keys/indices to extract from data"
            ),
            ModuleInput(
                name="selected_group_configs",
                type="array",
                required=False,
                description="Array of selected group config objects (legacy)"
            )
        ]

    @property
    def outputs(self) -> List[ModuleOutput]:
        return [
            ModuleOutput(
                name="merged_prompt",
                type="string",
                description="Merged system prompt with shared + group instructions"
            )
        ]

    def execute(self, inputs: Dict[str, Any], context) -> Dict[str, Any]:
        """Execute prompt building"""
        try:
            shared_path = self.get_input_value(inputs, 'shared_instructions_path')
            data = self.get_input_value(inputs, 'data')
            selected_indices = self.get_input_value(inputs, 'selected_indices')
            selected_group_configs = self.get_input_value(inputs, 'selected_group_configs')

            # Get workflow directory from context
            workflow_dir = context.services.get('workflow_dir', '.')

            # Read shared instructions
            shared_full_path = os.path.join(workflow_dir, shared_path)
            if not os.path.exists(shared_full_path):
                raise ModuleExecutionError(
                    self.module_id,
                    f"Shared instructions file not found: {shared_full_path}"
                )

            with open(shared_full_path, 'r', encoding='utf-8') as f:
                merged_prompt = f.read()

            context.logger.info(f"Loaded shared instructions from: {shared_path}")

            # Build list of groups to process
            groups_to_process = []

            # Preferred: data + selected_indices
            if data and selected_indices:
                for idx in selected_indices:
                    if isinstance(data, dict) and idx in data:
                        groups_to_process.append((idx, data[idx]))
                    elif isinstance(data, list) and isinstance(idx, int) and 0 <= idx < len(data):
                        groups_to_process.append((idx, data[idx]))
            # Legacy: selected_group_configs array
            elif selected_group_configs:
                configs = selected_group_configs if isinstance(selected_group_configs, list) else [selected_group_configs]
                for group in configs:
                    groups_to_process.append((group.get('label', 'unknown'), group))

            # Process each group
            for group_key, group in groups_to_process:
                prompt_instructions_path = group.get('prompt_instructions')
                if not prompt_instructions_path:
                    context.logger.warning(f"No prompt_instructions for group '{group_key}', skipping")
                    continue

                group_full_path = os.path.join(workflow_dir, prompt_instructions_path)
                if not os.path.exists(group_full_path):
                    raise ModuleExecutionError(
                        self.module_id,
                        f"Group instructions file not found: {group_full_path}"
                    )

                with open(group_full_path, 'r', encoding='utf-8') as f:
                    group_instructions = f.read()

                merged_prompt += f"\n\n{group_instructions}"
                context.logger.info(f"Appended instructions for group: {group_key}")

            context.logger.info(
                f"Built merged prompt with {len(groups_to_process)} groups "
                f"({len(merged_prompt)} characters)"
            )

            return {
                "merged_prompt": merged_prompt
            }

        except Exception as e:
            raise ModuleExecutionError(
                self.module_id,
                f"Failed to build grouped prompt: {str(e)}",
                e
            )
