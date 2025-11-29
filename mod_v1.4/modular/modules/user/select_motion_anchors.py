"""
Select Motion Anchors Module - User selects motion anchors from planned and detected lists
"""

from typing import Dict, Any, List
from engine.module_interface import Module, ModuleInput, ModuleOutput, ModuleExecutionError


class SelectMotionAnchorsModule(Module):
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

    def execute(self, inputs: Dict[str, Any], context) -> Dict[str, Any]:
        """Execute motion anchor selection"""
        try:
            planned_anchors = inputs.get('planned_anchors', []) or []
            detected_anchors = inputs.get('detected_anchors', []) or []
            prompt = self.get_input_value(inputs, 'prompt')

            # Build combined list with source markers
            all_anchors = []

            # Add planned anchors
            context.logger.info("\n" + "=" * 70)
            context.logger.info("PLANNED MOTION ANCHORS (from scene expansion)")
            context.logger.info("=" * 70)

            for i, anchor in enumerate(planned_anchors):
                if anchor:  # Skip None/empty anchors
                    element = anchor.get('element', 'Unknown')
                    motion = anchor.get('motion', '')
                    speed = anchor.get('speed', '')

                    display_num = len(all_anchors) + 1
                    context.logger.info(f"  [{display_num}] {element}")
                    context.logger.info(f"      Motion: {motion}")
                    context.logger.info(f"      Speed: {speed}")
                    context.logger.info("")

                    all_anchors.append({
                        'source': 'planned',
                        'element': element,
                        'motion': motion,
                        'speed': speed,
                        'display_num': display_num
                    })

            # Add detected anchors
            context.logger.info("-" * 70)
            context.logger.info("DETECTED MOTION ANCHORS (from image analysis)")
            context.logger.info("-" * 70)

            for anchor in detected_anchors:
                element = anchor.get('element', 'Unknown')
                motion_type = anchor.get('motion_type', '')
                location = anchor.get('location', '')

                display_num = len(all_anchors) + 1
                context.logger.info(f"  [{display_num}] {element}")
                context.logger.info(f"      Motion: {motion_type}")
                context.logger.info(f"      Location: {location}")
                context.logger.info("")

                all_anchors.append({
                    'source': 'detected',
                    'element': element,
                    'motion': motion_type,
                    'location': location,
                    'display_num': display_num
                })

            context.logger.info("=" * 70)

            if not all_anchors:
                context.logger.warning("No motion anchors available!")
                return {
                    "selected_anchors": [],
                    "selected_anchor_descriptions": ""
                }

            # Get user selection
            context.logger.info(f"\n{prompt}")
            input_prompt = f"Select anchors (1-{len(all_anchors)}, space or comma-separated, or 'all'): "

            while True:
                try:
                    if hasattr(context, 'router') and context.router:
                        user_input = context.router.prompt(input_prompt).strip().lower()
                    else:
                        user_input = input(input_prompt).strip().lower()

                    if not user_input:
                        context.logger.warning("Please select at least one anchor.")
                        continue

                    # Handle 'all' selection
                    if user_input == 'all':
                        selected_indices = list(range(len(all_anchors)))
                        break

                    # Parse comma or space-separated values
                    if ',' in user_input:
                        selections = [s.strip() for s in user_input.split(',')]
                    else:
                        selections = user_input.split()

                    selected_indices = []
                    valid = True

                    for sel in selections:
                        try:
                            num = int(sel)
                            if 1 <= num <= len(all_anchors):
                                selected_indices.append(num - 1)
                            else:
                                context.logger.warning(f"Selection {num} is out of range (1-{len(all_anchors)}).")
                                valid = False
                                break
                        except ValueError:
                            context.logger.warning(f"Invalid input '{sel}'. Please enter numbers.")
                            valid = False
                            break

                    if valid and selected_indices:
                        break

                except EOFError:
                    raise ModuleExecutionError(
                        self.module_id,
                        "Input stream closed",
                        None
                    )
                except KeyboardInterrupt:
                    raise ModuleExecutionError(
                        self.module_id,
                        "User interrupted selection",
                        None
                    )

            # Build selected anchors and description string
            selected_anchors = [all_anchors[i] for i in selected_indices]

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

            context.logger.info(f"\nSelected {len(selected_anchors)} anchor(s):")
            context.logger.info(selected_anchor_descriptions)

            return {
                "selected_anchors": selected_anchors,
                "selected_anchor_descriptions": selected_anchor_descriptions
            }

        except ModuleExecutionError:
            raise
        except Exception as e:
            raise ModuleExecutionError(
                self.module_id,
                f"Failed to select motion anchors: {str(e)}",
                e
            )
