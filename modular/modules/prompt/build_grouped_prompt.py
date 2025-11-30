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
                name="group_details",
                type="object",
                required=True,
                description="Group details from select_model_groups module"
            ),
            ModuleInput(
                name="selected_groups",
                type="array",
                required=True,
                description="Array of selected group keys"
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
            group_details = self.get_input_value(inputs, 'group_details')
            selected_groups = self.get_input_value(inputs, 'selected_groups')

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

            # Append each selected group's instructions
            for group_key in selected_groups:
                if group_key not in group_details:
                    context.logger.warning(f"Group '{group_key}' not found in group_details, skipping")
                    continue

                group = group_details[group_key]
                prompt_instructions_path = group.get('prompt_instructions')

                if not prompt_instructions_path:
                    context.logger.warning(f"No prompt_instructions defined for group '{group_key}', skipping")
                    continue

                group_full_path = os.path.join(workflow_dir, prompt_instructions_path)
                if not os.path.exists(group_full_path):
                    raise ModuleExecutionError(
                        self.module_id,
                        f"Group instructions file not found: {group_full_path}"
                    )

                with open(group_full_path, 'r', encoding='utf-8') as f:
                    group_instructions = f.read()

                # Append with separator
                merged_prompt += f"\n\n{group_instructions}"

                context.logger.info(f"Appended instructions for group: {group_key}")

            context.logger.info(
                f"Built merged prompt with {len(selected_groups)} groups "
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
