"""
Select Motion Anchors Module - User selects motion anchors from planned and detected lists
"""

from typing import Dict, Any, List, Optional
from engine.module_interface import (
    InteractiveModule, ModuleInput, ModuleOutput, ModuleExecutionError,
    InteractionType, InteractionRequest, InteractionResponse, SelectOption
)


class SelectMotionAnchorsModule(InteractiveModule):
    """
    Module for user selection of motion anchors.
    Displays both planned anchors (from context) and detected anchors (from image analysis).
    User can select from either list.

    Inputs:
        - planned_anchors: Array of planned motion anchors from step 1 (animation_plan)
        - detected_anchors: Array of detected motion anchors from image analysis
        - prompt: Text prompt to display to user (optional)

    Outputs:
        - selected_anchors: Array of selected anchor objects
        - selected_anchor_descriptions: Formatted string of selected anchors for prompt use
    """

    @property
    def module_id(self) -> str:
        return "user.select_motion_anchors"

    @property
    def inputs(self) -> List[ModuleInput]:
        return [
            ModuleInput(
                name="planned_anchors",
                type="array",
                required=True,
                description="Planned motion anchors from step 1"
            ),
            ModuleInput(
                name="detected_anchors",
                type="array",
                required=True,
                description="Detected motion anchors from image analysis"
            ),
            ModuleInput(
                name="prompt",
                type="string",
                required=False,
                default="Select motion anchors to use for video generation",
                description="Prompt text to display"
            )
        ]

    @property
    def outputs(self) -> List[ModuleOutput]:
        return [
            ModuleOutput(
                name="selected_anchors",
                type="array",
                description="Array of selected anchor objects"
            ),
            ModuleOutput(
                name="selected_anchor_descriptions",
                type="string",
                description="Formatted string of selected anchors for prompt use"
            )
        ]

    def _build_anchor_list(self, planned_anchors: List, detected_anchors: List) -> List[Dict]:
        """Build combined list of all anchors with source markers"""
        all_anchors = []

        # Add planned anchors
        for anchor in planned_anchors:
            if anchor:  # Skip None/empty anchors
                element = anchor.get('element', 'Unknown')
                motion = anchor.get('motion', '')
                speed = anchor.get('speed', '')

                all_anchors.append({
                    'source': 'planned',
                    'element': element,
                    'motion': motion,
                    'speed': speed,
                    'display_num': len(all_anchors) + 1
                })

        # Add detected anchors
        for anchor in detected_anchors:
            element = anchor.get('element', 'Unknown')
            motion_type = anchor.get('motion_type', '')
            location = anchor.get('location', '')

            all_anchors.append({
                'source': 'detected',
                'element': element,
                'motion': motion_type,
                'location': location,
                'display_num': len(all_anchors) + 1
            })

        return all_anchors

    def get_interaction_request(
        self,
        inputs: Dict[str, Any],
        context
    ) -> Optional[InteractionRequest]:
        """Build the interaction request for motion anchor selection"""
        planned_anchors = inputs.get('planned_anchors', []) or []
        detected_anchors = inputs.get('detected_anchors', []) or []
        prompt = self.get_input_value(inputs, 'prompt')

        all_anchors = self._build_anchor_list(planned_anchors, detected_anchors)

        if not all_anchors:
            # No anchors - return empty result immediately
            return None

        # Build options
        options = []
        for anchor in all_anchors:
            element = anchor['element']
            motion = anchor['motion']

            if anchor['source'] == 'planned':
                speed = anchor.get('speed', '')
                description = f"Motion: {motion}, Speed: {speed}"
                label = f"[Planned] {element}"
            else:
                location = anchor.get('location', '')
                description = f"Motion: {motion}, Location: {location}"
                label = f"[Detected] {element}"

            options.append(SelectOption(
                id=str(anchor['display_num'] - 1),
                label=label,
                description=description,
                metadata=anchor
            ))

        # Add "Select All" as an extra option
        extra_options = [
            SelectOption(
                id="all",
                label="Select All",
                description="Select all available motion anchors",
                metadata={'select_all': True}
            )
        ]

        return InteractionRequest(
            interaction_id=f"motion_anchors_{id(self)}",
            interaction_type=InteractionType.SELECT_FROM_LIST,
            title="Select Motion Anchors",
            prompt=prompt,
            description="Choose motion anchors for video generation",
            options=options,
            min_selections=1,
            max_selections=len(options),
            allow_custom=False,
            extra_options=extra_options,
            context={
                'multi_select': True,
                'planned_count': len(planned_anchors),
                'detected_count': len(detected_anchors)
            }
        )

    def execute_with_response(
        self,
        inputs: Dict[str, Any],
        context,
        response: InteractionResponse
    ) -> Dict[str, Any]:
        """Process the user's selection and return results"""
        planned_anchors = inputs.get('planned_anchors', []) or []
        detected_anchors = inputs.get('detected_anchors', []) or []

        all_anchors = self._build_anchor_list(planned_anchors, detected_anchors)

        if not all_anchors:
            return {
                "selected_anchors": [],
                "selected_anchor_descriptions": ""
            }

        # Check for "select all"
        selected_indices = []

        if response.selected_options:
            for opt in response.selected_options:
                if isinstance(opt, dict):
                    if opt.get('metadata', {}).get('select_all'):
                        selected_indices = list(range(len(all_anchors)))
                        break
                    idx = int(opt.get('id', 0))
                    selected_indices.append(idx)
                elif hasattr(opt, 'metadata'):
                    if opt.metadata.get('select_all'):
                        selected_indices = list(range(len(all_anchors)))
                        break
                    idx = int(opt.id)
                    selected_indices.append(idx)

        if not selected_indices and response.selected_indices:
            selected_indices = response.selected_indices

        # Build selected anchors and description string
        selected_anchors = [all_anchors[i] for i in selected_indices if i < len(all_anchors)]

        # Format descriptions for prompt use
        descriptions = []
        for anchor in selected_anchors:
            element = anchor['element']
            motion = anchor['motion']
            if anchor['source'] == 'planned':
                speed = anchor.get('speed', '')
                descriptions.append(f"- {element}: {motion} ({speed})")
            else:
                location = anchor.get('location', '')
                descriptions.append(f"- {element}: {motion} (at {location})")

        selected_anchor_descriptions = "\n".join(descriptions)

        context.logger.info(f"Selected {len(selected_anchors)} anchor(s)")

        return {
            "selected_anchors": selected_anchors,
            "selected_anchor_descriptions": selected_anchor_descriptions
        }
