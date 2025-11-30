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
                name="merged_schema",
                type="object",
                description="Merged JSON schema with all selected models"
            )
        ]

    def execute(self, inputs: Dict[str, Any], context) -> Dict[str, Any]:
        """Execute schema building"""
        try:
            group_details = self.get_input_value(inputs, 'group_details')
            selected_groups = self.get_input_value(inputs, 'selected_groups')

            # Get workflow directory from context
            workflow_dir = context.services.get('workflow_dir', '.')

            # Initialize merged schema structure
            merged_properties = {}
            merged_required = []

            # Load and merge each group's schema
            for group_key in selected_groups:
                if group_key not in group_details:
                    context.logger.warning(f"Group '{group_key}' not found in group_details, skipping")
                    continue

                group = group_details[group_key]
                schema_path = group.get('schema')

                if not schema_path:
                    context.logger.warning(f"No schema defined for group '{group_key}', skipping")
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
                    f"Merged schema for group '{group_key}': "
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
