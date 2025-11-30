"""
Build Video Review Groups Module - Creates groups with prompt keys for review_grouped_prompts
"""

import json
from pathlib import Path
from typing import Dict, Any, List
from engine.module_interface import ExecutableModule, ModuleInput, ModuleOutput, ModuleExecutionError


class BuildVideoReviewGroupsModule(ExecutableModule):
    """
    Module for building review groups by extracting prompt keys from schemas.

    Takes selected groups and their schemas, extracts prompt keys from each schema,
    and builds the groups structure needed by review_grouped_prompts module.

    Inputs:
        - selected_groups: Array of selected group keys (from select_model_groups)
        - group_details: Group details with schema path (from select_model_groups)

    Outputs:
        - review_groups: Object mapping group keys to arrays of prompt keys
    """

    @property
    def module_id(self) -> str:
        return "transform.build_video_review_groups"

    @property
    def inputs(self) -> List[ModuleInput]:
        return [
            ModuleInput(
                name="selected_groups",
                type="array",
                required=True,
                description="Array of selected group keys"
            ),
            ModuleInput(
                name="group_details",
                type="object",
                required=True,
                description="Group details from select_model_groups (must include 'schema' path)"
            )
        ]

    @property
    def outputs(self) -> List[ModuleOutput]:
        return [
            ModuleOutput(
                name="review_groups",
                type="object",
                description="Groups object mapping group keys to arrays of prompt keys"
            )
        ]

    def _extract_prompt_keys_from_schema(self, schema: Dict, group_key: str) -> List[str]:
        """
        Extract prompt keys from a schema.

        Looks for: schema.properties.prompts.properties.<group_key>.properties
        Returns the keys of that object.
        """
        try:
            props = schema.get('properties', {})
            prompts = props.get('prompts', {})
            prompts_props = prompts.get('properties', {})
            group_schema = prompts_props.get(group_key, {})
            group_props = group_schema.get('properties', {})
            return list(group_props.keys())
        except Exception:
            return []

    def execute(self, inputs: Dict[str, Any], context) -> Dict[str, Any]:
        """Build video review groups by extracting prompt keys from schemas"""
        try:
            selected_groups = self.get_input_value(inputs, 'selected_groups')
            group_details = self.get_input_value(inputs, 'group_details')

            review_groups = {}
            workflow_base = context.workflow_path

            for group_key in selected_groups:
                if group_key not in group_details:
                    context.logger.warning(f"Group '{group_key}' not in group_details, skipping")
                    continue

                group = group_details[group_key]
                schema_path = group.get('schema')

                if not schema_path:
                    context.logger.warning(f"Group '{group_key}' has no schema path, skipping")
                    continue

                # Load schema file
                full_path = Path(workflow_base) / schema_path
                if not full_path.exists():
                    context.logger.warning(f"Schema file not found: {full_path}")
                    continue

                with open(full_path, 'r', encoding='utf-8') as f:
                    schema = json.load(f)

                # Extract prompt keys from schema
                prompt_keys = self._extract_prompt_keys_from_schema(schema, group_key)

                if not prompt_keys:
                    context.logger.warning(f"No prompt keys found in schema for group '{group_key}'")

                review_groups[group_key] = prompt_keys

            context.logger.debug(
                f"Built review groups with {len(review_groups)} groups: {', '.join(review_groups.keys())}"
            )

            return {
                "review_groups": review_groups
            }

        except Exception as e:
            raise ModuleExecutionError(
                self.module_id,
                f"Failed to build video review groups: {str(e)}",
                e
            )
