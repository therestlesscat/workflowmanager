"""
Assemble Weighted Prompts Module - Converts structured segments into MJ weighted format
"""

from typing import Dict, Any, List
from engine.module_interface import ExecutableModule, ModuleInput, ModuleOutput, ModuleExecutionError


class AssembleWeightedPromptsModule(ExecutableModule):
    """
    Assembles structured prompt segments into Midjourney weighted format.

    Takes JSON segments (subject, environment, objects, motion, atmosphere)
    and combines them with :: weights into final MJ prompt string.

    Format: Art style: ... [subject]::3 [environment]::2 [objects]::1.5 [motion]::1.5 [atmosphere]::1 --params

    Inputs:
        - prompts_data: The structured prompts from API response
        - style_prefix: Style tag to prepend (default: "Art style: anime/ghibli/lofi style, cel shading.")
        - suffix_params: MJ parameters to append (default: "--niji 6 --ar 2:3 --style raw --stylize 300")
        - weights: Optional custom weights dict (default: subject=3, environment=2, objects=1.5, motion=1.5, atmosphere=1)

    Outputs:
        - assembled_prompts: Dict with assembled prompt strings keyed by prompt name
    """

    # Default weights for each segment
    # Note: particles are merged into environment, not a separate weighted segment
    DEFAULT_WEIGHTS = {
        "subject": 3,
        "environment": 2,
        "objects": 1.5,
        "motion": 1.5,
        "atmosphere": 1
    }

    # Default segment order (subject first = highest priority in MJ)
    DEFAULT_SEGMENT_ORDER = ["subject", "environment", "objects", "motion", "atmosphere"]

    DEFAULT_STYLE = "Art style: anime/ghibli/lofi style, cel shading."
    DEFAULT_SUFFIX = "--niji 6 --ar 2:3 --style raw --stylize 300"

    @property
    def module_id(self) -> str:
        return "prompt.assemble_weighted_prompts"

    @property
    def inputs(self) -> List[ModuleInput]:
        return [
            ModuleInput(
                name="prompts_data",
                type="object",
                required=True,
                description="Structured prompts data with segments"
            ),
            ModuleInput(
                name="style_prefix",
                type="string",
                required=False,
                default="Art style: anime/ghibli/lofi style, cel shading.",
                description="Style tag to prepend to prompt"
            ),
            ModuleInput(
                name="suffix_params",
                type="string",
                required=False,
                default="--niji 6 --ar 2:3 --style raw --stylize 300",
                description="MJ parameters to append"
            ),
            ModuleInput(
                name="weights",
                type="object",
                required=False,
                default=None,
                description="Custom weights for segments (subject, environment, objects, motion, atmosphere)"
            ),
            ModuleInput(
                name="segment_order",
                type="array",
                required=False,
                default=None,
                description="Order of segments to assemble (default: subject, environment, objects, motion, atmosphere)"
            ),
            ModuleInput(
                name="merge_particles_into",
                type="string",
                required=False,
                default="environment",
                description="Which segment to merge particles into (default: environment)"
            )
        ]

    @property
    def outputs(self) -> List[ModuleOutput]:
        return [
            ModuleOutput(
                name="assembled_prompts",
                type="object",
                description="Dict with assembled prompt strings"
            )
        ]

    def execute(self, inputs: Dict[str, Any], context) -> Dict[str, Any]:
        """Assemble structured segments into weighted MJ prompts"""
        try:
            prompts_data = inputs['prompts_data']
            style_prefix = self.get_input_value(inputs, 'style_prefix') or self.DEFAULT_STYLE
            suffix_params = self.get_input_value(inputs, 'suffix_params') or self.DEFAULT_SUFFIX
            custom_weights = self.get_input_value(inputs, 'weights')
            custom_segment_order = self.get_input_value(inputs, 'segment_order')
            merge_particles_into = self.get_input_value(inputs, 'merge_particles_into') or 'environment'

            # Use custom values or defaults
            weights = custom_weights if custom_weights else self.DEFAULT_WEIGHTS
            segment_order = custom_segment_order if custom_segment_order else self.DEFAULT_SEGMENT_ORDER

            assembled = {}

            # Handle string input - try to parse as JSON
            if isinstance(prompts_data, str):
                import json
                try:
                    prompts_data = json.loads(prompts_data)
                    context.logger.debug("Parsed prompts_data from JSON string")
                except json.JSONDecodeError as e:
                    raise ModuleExecutionError(
                        self.module_id,
                        f"prompts_data is a string but not valid JSON: {str(e)[:100]}",
                        e
                    )

            # Validate prompts_data is a dict
            if not isinstance(prompts_data, dict):
                raise ModuleExecutionError(
                    self.module_id,
                    f"prompts_data must be a dict, got {type(prompts_data).__name__}",
                    None
                )

            # Get prompts dict - handle both direct and nested structure
            if 'prompts' in prompts_data:
                prompts = prompts_data['prompts']
            else:
                prompts = prompts_data

            for prompt_name, segments in prompts.items():
                # Skip if segments is not a dict (might be already assembled string from other models)
                if not isinstance(segments, dict):
                    # Pass through as-is if already a string
                    assembled[prompt_name] = segments
                    context.logger.info(f"Prompt '{prompt_name}' already assembled, passing through")
                    continue

                # Check if this has the segment structure we expect
                if 'subject' not in segments:
                    # Not our segment format, pass through
                    assembled[prompt_name] = str(segments)
                    context.logger.warning(f"Prompt '{prompt_name}' missing 'subject' segment, passing through")
                    continue

                # Assemble the weighted prompt
                assembled_prompt = self._assemble_prompt(
                    segments,
                    style_prefix,
                    suffix_params,
                    weights,
                    segment_order,
                    merge_particles_into,
                    context
                )
                assembled[prompt_name] = assembled_prompt

                # Log segment lengths for debugging
                segment_info = ", ".join([
                    f"{k}={len(v)}ch" for k, v in segments.items() if isinstance(v, str)
                ])
                context.logger.info(f"Assembled '{prompt_name}': {len(assembled_prompt)} chars ({segment_info})")

            return {"assembled_prompts": assembled}

        except Exception as e:
            raise ModuleExecutionError(
                self.module_id,
                f"Failed to assemble weighted prompts: {str(e)}",
                e
            )

    def _assemble_prompt(
        self,
        segments: Dict[str, str],
        style_prefix: str,
        suffix_params: str,
        weights: Dict[str, float],
        segment_order: List[str],
        merge_particles_into: str,
        context
    ) -> str:
        """Assemble a single prompt from segments"""

        # Get particles text to merge into specified segment
        particles_text = segments.get("particles", "").strip()

        parts = [style_prefix]

        for segment_name in segment_order:
            segment_text = segments.get(segment_name, "").strip()

            if not segment_text:
                context.logger.warning(f"Empty segment: {segment_name}")
                continue

            # Merge particles into the specified segment (configurable)
            if segment_name == merge_particles_into and particles_text:
                # Ensure proper separation with period
                if not segment_text.endswith('.'):
                    segment_text = segment_text + '.'
                segment_text = segment_text + ' ' + particles_text
                context.logger.info(f"Merged particles into environment segment")

            weight = weights.get(segment_name, 1)

            # Format weight - use integer if whole number, otherwise float
            if weight == int(weight):
                weight_str = str(int(weight))
            else:
                weight_str = str(weight)

            # Add segment with weight
            parts.append(f"{segment_text}::{weight_str}")

        # Join parts with space and add suffix
        assembled = " ".join(parts) + " " + suffix_params

        return assembled
