"""
Unified Select Module - Schema-based selection from any data structure

This module handles all selection scenarios using JSON Schema with display hints:
- Flat list selection (single or multi)
- Nested parent->child selection
- Object key selection
- Review/approval mode with retry

The schema defines:
- Structure (standard JSON Schema)
- Display hints (display, display_label)
- Selectability (selectable: true on arrays/objects that can be selected from)

Server sends raw data + schema to TUI.
TUI displays according to schema, returns indices only.
Workflow uses indices to access original raw data.
"""

from typing import Dict, Any, List, Optional
from engine.module_interface import (
    InteractiveModule, ModuleInput, ModuleOutput, ModuleExecutionError,
    InteractionType, InteractionRequest, InteractionResponse, SelectOption
)


class SelectModule(InteractiveModule):
    """
    Unified selection module using JSON Schema with display hints.

    Inputs:
        - data: Raw data to select from
        - schema: JSON Schema with display hints
        - prompt: Prompt text for user
        - multi_select: Allow multiple selections (default: false)
        - mode: "select" (default) or "review" (shows all, allows retry)

    Outputs:
        - selected_indices: Array of indices/keys representing selection
          Examples:
          - [0, 2] for selecting items 0 and 2 from flat array
          - ["sora", "midjourney"] for selecting keys from object
          - [["planned", 0], ["detected", 1]] for multi-source selection
          - [0, 1] for nested [parent_idx, child_idx]
    """

    @property
    def module_id(self) -> str:
        return "user.select"

    @property
    def inputs(self) -> List[ModuleInput]:
        return [
            ModuleInput(
                name="data",
                type="object",
                required=True,
                description="Raw data to select from (object or array)"
            ),
            ModuleInput(
                name="schema",
                type="object",
                required=True,
                description="JSON Schema with display hints (display, display_label, selectable)"
            ),
            ModuleInput(
                name="prompt",
                type="string",
                required=False,
                default="Make a selection",
                description="Prompt text for user"
            ),
            ModuleInput(
                name="multi_select",
                type="boolean",
                required=False,
                default=False,
                description="Allow multiple selections"
            ),
            ModuleInput(
                name="mode",
                type="string",
                required=False,
                default="select",
                description="Mode: 'select' for selection, 'review' for review with retry option"
            )
        ]

    @property
    def outputs(self) -> List[ModuleOutput]:
        return [
            ModuleOutput(
                name="selected_indices",
                type="array",
                description="Selection indices/keys - use to access original data"
            ),
            ModuleOutput(
                name="retry_requested",
                type="boolean",
                description="Whether retry was requested (review mode)"
            ),
            ModuleOutput(
                name="retry_feedback",
                type="string",
                description="Feedback text for retry"
            ),
            ModuleOutput(
                name="retry_groups",
                type="array",
                description="Groups selected for retry (review mode)"
            ),
            ModuleOutput(
                name="jump_back_requested",
                type="boolean",
                description="Whether jump back was requested"
            ),
            ModuleOutput(
                name="jump_back_target",
                type="string",
                description="Target for jump back"
            )
        ]

    def requires_interaction(self) -> bool:
        return True

    def get_interaction_request(
        self,
        inputs: Dict[str, Any],
        context
    ) -> Optional[InteractionRequest]:
        """Build interaction request with schema for TUI to render."""
        data = inputs['data']
        schema = inputs['schema']
        prompt = self.get_input_value(inputs, 'prompt')
        multi_select = self.get_input_value(inputs, 'multi_select')
        mode = self.get_input_value(inputs, 'mode')

        # Get retryable config from context (set by workflow processor)
        retryable = getattr(context, 'retryable', None)

        # Determine interaction type based on mode
        if mode == "review":
            interaction_type = InteractionType.REVIEW_GROUPED
        else:
            interaction_type = InteractionType.SELECT_FROM_STRUCTURED

        return InteractionRequest(
            interaction_type=interaction_type,
            interaction_id=f"select_{id(self)}",
            prompt=prompt,
            title=prompt,
            options=[],  # TUI will build options from data + schema
            extra_options=[],  # No longer used - options come from retryable config
            display_data={
                "data": data,
                "schema": schema,
                "multi_select": multi_select,
                "mode": mode,
                "retryable": retryable
            },
            context={
                "module_id": self.module_id
            }
        )

    def execute_with_response(
        self,
        inputs: Dict[str, Any],
        context,
        response: InteractionResponse
    ) -> Dict[str, Any]:
        """Process selection response - just return indices."""
        # Handle cancellation
        if response.cancelled:
            raise ModuleExecutionError(
                self.module_id,
                "User cancelled selection",
                None
            )

        # Handle jump back
        if response.jump_back_requested:
            return {
                "selected_indices": [],
                "retry_requested": False,
                "retry_feedback": "",
                "retry_groups": [],
                "jump_back_requested": True,
                "jump_back_target": response.jump_back_target
            }

        # Handle retry (review mode)
        if response.retry_requested:
            return {
                "selected_indices": [],
                "retry_requested": True,
                "retry_feedback": response.retry_feedback or "",
                "retry_groups": response.retry_groups or [],
                "jump_back_requested": False,
                "jump_back_target": ""
            }

        # Get indices from response
        selected_indices = response.selected_indices or []

        # Also check for indices in selected_options metadata (fallback)
        if not selected_indices and response.selected_options:
            for opt in response.selected_options:
                if isinstance(opt, dict):
                    idx = opt.get('metadata', {}).get('indices')
                    if idx:
                        selected_indices = idx if isinstance(idx, list) else [idx]
                        break
                    idx = opt.get('metadata', {}).get('_index')
                    if idx is not None:
                        selected_indices = [idx] if isinstance(idx, int) else idx
                        break

        context.logger.debug(f"Selection indices: {selected_indices}")

        return {
            "selected_indices": selected_indices,
            "retry_requested": False,
            "retry_feedback": "",
            "retry_groups": [],
            "jump_back_requested": False,
            "jump_back_target": ""
        }
