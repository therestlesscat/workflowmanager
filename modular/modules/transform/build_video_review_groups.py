"""
Build Video Review Groups Module - Creates groups with labels for video prompt review
"""

from typing import Dict, Any, List
from engine.module_interface import Module, ModuleInput, ModuleOutput, ModuleExecutionError


class BuildVideoReviewGroupsModule(Module):
    """
    Module for building video review groups with labels from selected model groups.

    Takes selected groups and builds the groups structure needed by video review modules.

    Inputs:
        - selected_groups: Array of selected group keys (from select_model_groups)
        - group_details: Group details with label field (from select_model_groups)

    Outputs:
        - review_groups: Object mapping group keys to labels for review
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
                description="Group details from select_model_groups"
            )
        ]

    @property
    def outputs(self) -> List[ModuleOutput]:
        return [
            ModuleOutput(
                name="review_groups",
                type="object",
                description="Groups object mapping group keys to labels"
            )
        ]

    def execute(self, inputs: Dict[str, Any], context) -> Dict[str, Any]:
        """Build video review groups"""
        try:
            selected_groups = self.get_input_value(inputs, 'selected_groups')
            group_details = self.get_input_value(inputs, 'group_details')

            review_groups = {}

            for group_key in selected_groups:
                if group_key not in group_details:
                    context.logger.warning(f"Group '{group_key}' not in group_details, skipping")
                    continue

                group = group_details[group_key]
                label = group.get('label', group_key)

                review_groups[group_key] = label

            context.logger.debug(
                f"Built video review groups with {len(review_groups)} groups: {', '.join(review_groups.keys())}"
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
