"""
Build Review Groups Module - Creates groups parameter for review from selected groups
"""

from typing import Dict, Any, List
from engine.module_interface import ExecutableModule, ModuleInput, ModuleOutput, ModuleExecutionError


class BuildReviewGroupsModule(ExecutableModule):
    """
    Module for building review groups parameter from selected model groups.

    Takes selected groups and builds the groups structure needed by review modules.

    Inputs:
        - selected_groups: Array of selected group keys (from select_model_groups)
        - group_details: Group details with models array (from select_model_groups)

    Outputs:
        - review_groups: Object mapping group names to model arrays for review
    """

    @property
    def module_id(self) -> str:
        return "transform.build_review_groups"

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
                description="Group details from select_model_groups"
            )
        ]

    @property
    def outputs(self) -> List[ModuleOutput]:
        return [
            ModuleOutput(
                name="review_groups",
                type="object",
                description="Groups object mapping group names to model arrays"
            )
        ]

    def execute(self, inputs: Dict[str, Any], context) -> Dict[str, Any]:
        """Build review groups"""
        try:
            selected_groups = self.get_input_value(inputs, 'selected_groups')
            group_details = self.get_input_value(inputs, 'group_details')

            review_groups = {}

            for group_key in selected_groups:
                if group_key not in group_details:
                    context.logger.warning(f"Group '{group_key}' not in group_details, skipping")
                    continue

                group = group_details[group_key]
                models = group.get('models', [])

                review_groups[group_key] = models

            context.logger.debug(
                f"Built review groups with {len(review_groups)} groups: {', '.join(review_groups.keys())}"
            )

            return {
                "review_groups": review_groups
            }

        except Exception as e:
            raise ModuleExecutionError(
                self.module_id,
                f"Failed to build review groups: {str(e)}",
                e
            )
