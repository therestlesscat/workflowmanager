"""
Build Dynamic Schema Module - Dynamically builds JSON schema from selected groups
"""

from typing import Dict, Any, List
from engine.module_interface import ExecutableModule, ModuleInput, ModuleOutput, ModuleExecutionError
import os
import json


class BuildDynamicSchemaModule(ExecutableModule):
    """
    Module for building dynamic JSON schemas by merging group-specific schemas.

    Merges schema files for each selected group into a single schema.

    Inputs:
        - group_details: Group details from select_model_groups module
        - selected_groups: Array of selected group keys

    Outputs:
        - merged_schema: Combined schema with all selected models
    """

    @property
    def module_id(self) -> str:
        return "transform.build_dynamic_schema"

    @property
    def inputs(self) -> List[ModuleInput]:
        return [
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
                name="merged_schema",
                type="object",
                description="Merged JSON schema with all selected models"
            )
        ]

    def execute(self, inputs: Dict[str, Any], context) -> Dict[str, Any]:
        """Execute schema building"""
        try:
            data = self.get_input_value(inputs, 'data')
            selected_indices = self.get_input_value(inputs, 'selected_indices')
            selected_group_configs = self.get_input_value(inputs, 'selected_group_configs')

            # Get workflow directory from context
            workflow_dir = context.services.get('workflow_dir', '.')

            # Initialize merged schema structure
            merged_properties = {}
            merged_required = []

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
                groups_to_process = [(g.get('label', 'unknown'), g) for g in configs]

            # Load and merge each group's schema
            for group_label, group in groups_to_process:
                schema_path = group.get('schema')

                if not schema_path:
                    context.logger.warning(f"No schema defined for group '{group_label}', skipping")
                    continue

                schema_full_path = os.path.join(workflow_dir, schema_path)
                if not os.path.exists(schema_full_path):
                    raise ModuleExecutionError(
                        self.module_id,
                        f"Schema file not found: {schema_full_path}"
                    )

                # Load schema file
                with open(schema_full_path, 'r', encoding='utf-8') as f:
                    group_schema = json.load(f)

                # Extract properties and required from group schema
                # Expected structure: { "properties": { "prompts": { "properties": {...}, "required": [...] } } }
                prompts_schema = group_schema.get('properties', {}).get('prompts', {})
                group_properties = prompts_schema.get('properties', {})
                group_required = prompts_schema.get('required', [])

                # Merge into combined schema
                merged_properties.update(group_properties)
                merged_required.extend(group_required)

                context.logger.info(
                    f"Merged schema for group '{group_label}': "
                    f"{len(group_properties)} properties, {len(group_required)} required"
                )

            # Build final merged schema
            merged_schema = {
                "type": "object",
                "properties": {
                    "prompts": {
                        "type": "object",
                        "properties": merged_properties,
                        "required": merged_required,
                        "additionalProperties": False
                    }
                },
                "required": ["prompts"],
                "additionalProperties": False
            }

            context.logger.info(
                f"Built merged schema with {len(merged_properties)} total properties, "
                f"{len(merged_required)} required fields"
            )

            return {
                "merged_schema": merged_schema
            }

        except Exception as e:
            raise ModuleExecutionError(
                self.module_id,
                f"Failed to build dynamic schema: {str(e)}",
                e
            )
