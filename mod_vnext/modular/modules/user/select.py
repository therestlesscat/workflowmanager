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
- Selectability (selectable: true on arrays that can be selected from)
"""

from typing import Dict, Any, List, Optional
from engine.module_interface import (
    InteractiveModule, ModuleInput, ModuleOutput, ModuleExecutionError,
    InteractionType, InteractionRequest, InteractionResponse, SelectOption
)


class SelectModule(InteractiveModule):
    """
    Unified selection module using JSON Schema with display hints.

    The schema uses standard JSON Schema with custom display extensions:
    - display: true/false - whether to show this field
    - display_label: string - label to show for this field
    - selectable: true/false - whether this array level can be selected from

    Inputs:
        - data: Raw data to select from
        - schema: JSON Schema with display hints
        - prompt: Prompt text for user
        - multi_select: Allow multiple selections (default: false)
        - mode: "select" (default) or "review" (shows all, allows retry)

    Outputs:
        - selected_indices: Array of indices representing selection path [x] or [x, y] etc.
        - selected_value: The selected value(s) extracted from data
        - selected_parent: Parent object (for nested selections)
        - retry_requested: Boolean if retry was requested (review mode)
        - retry_feedback: Feedback text for retry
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
            ),
            ModuleInput(
                name="retry_options",
                type="object",
                required=False,
                default={},
                description="Jump back options for navigation"
            )
        ]

    @property
    def outputs(self) -> List[ModuleOutput]:
        return [
            ModuleOutput(
                name="selected_indices",
                type="array",
                description="Selection path as indices, e.g., [0] for flat, [1, 2] for nested"
            ),
            ModuleOutput(
                name="selected_value",
                type="object",
                description="The selected value(s) extracted from data"
            ),
            ModuleOutput(
                name="selected_parent",
                type="object",
                description="Parent object for nested selections (null for flat)"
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

    def _find_selection_path(self, schema: Dict, path: List[str] = None) -> List[str]:
        """
        Find the path to the selectable array in the schema.
        Returns list of keys to traverse to reach selectable items.
        """
        if path is None:
            path = []

        schema_type = schema.get('type')

        if schema_type == 'array':
            if schema.get('selectable'):
                return path
            # Check items for nested selectable
            items_schema = schema.get('items', {})
            return self._find_selection_path(items_schema, path)

        elif schema_type == 'object':
            properties = schema.get('properties', {})
            for key, prop_schema in properties.items():
                if prop_schema.get('type') == 'array':
                    if prop_schema.get('selectable'):
                        return path + [key]
                    # Check nested
                    nested_path = self._find_selection_path(prop_schema, path + [key])
                    if nested_path != path + [key]:
                        return nested_path

        return path

    def _get_data_at_path(self, data: Any, path: List[str]) -> Any:
        """Navigate data structure using path keys."""
        current = data
        for key in path:
            if isinstance(current, dict):
                current = current.get(key)
            elif isinstance(current, list) and key.isdigit():
                current = current[int(key)]
            else:
                return None
        return current

    def _extract_by_indices(self, data: Any, schema: Dict, indices: List[int]) -> tuple:
        """
        Extract selected value and parent from data using indices.
        Returns (selected_value, selected_parent)
        """
        # Find the selection path in schema
        selection_path = self._find_selection_path(schema)

        if not selection_path:
            # Flat array at root or direct object
            if isinstance(data, list):
                if len(indices) == 1:
                    return data[indices[0]], None
                else:
                    # Multi-select
                    return [data[i] for i in indices], None
            return data, None

        # Navigate to parent array
        current_data = data
        current_schema = schema
        parent = None

        for i, key in enumerate(selection_path[:-1]):
            if isinstance(current_data, dict):
                current_data = current_data.get(key, [])
                current_schema = current_schema.get('properties', {}).get(key, {})

        # Get the selectable array
        final_key = selection_path[-1] if selection_path else None

        if final_key and isinstance(current_data, dict):
            selectable_array = current_data.get(final_key, [])
        else:
            selectable_array = current_data if isinstance(current_data, list) else []

        # Handle nested selection [parent_idx, child_idx]
        if len(indices) >= 2:
            parent_array_key = selection_path[0] if selection_path else None
            parent_array = data.get(parent_array_key, []) if parent_array_key else data

            if isinstance(parent_array, list) and indices[0] < len(parent_array):
                parent = parent_array[indices[0]]

                # Find child array in parent
                child_key = selection_path[-1] if len(selection_path) > 1 else None
                if child_key and isinstance(parent, dict):
                    child_array = parent.get(child_key, [])
                    if indices[1] < len(child_array):
                        return child_array[indices[1]], parent

        # Single level selection
        elif len(indices) == 1:
            if indices[0] < len(selectable_array):
                return selectable_array[indices[0]], None

        return None, None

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
        retry_options = self.get_input_value(inputs, 'retry_options') or {}

        # Build extra options for jump back / retry
        extra_opts = []
        if retry_options:
            for opt_id, opt_config in retry_options.items():
                extra_opts.append(SelectOption(
                    id=opt_id,
                    label=opt_config.get('description', opt_id),
                    description="",
                    metadata=opt_config
                ))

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
            extra_options=extra_opts,
            display_data={
                "data": data,
                "schema": schema,
                "multi_select": multi_select,
                "mode": mode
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
        """Process selection response using indices."""
        data = inputs['data']
        schema = inputs['schema']
        mode = self.get_input_value(inputs, 'mode')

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
                "selected_value": None,
                "selected_parent": None,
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
                "selected_value": None,
                "selected_parent": None,
                "retry_requested": True,
                "retry_feedback": response.retry_feedback or "",
                "retry_groups": response.retry_groups or [],
                "jump_back_requested": False,
                "jump_back_target": ""
            }

        # Extract indices from response
        selected_indices = response.selected_indices or []

        # Also check for indices in selected_options metadata
        if not selected_indices and response.selected_options:
            for opt in response.selected_options:
                if isinstance(opt, dict):
                    idx = opt.get('metadata', {}).get('indices')
                    if idx:
                        selected_indices = idx if isinstance(idx, list) else [idx]
                        break
                    # Fallback to _index
                    idx = opt.get('metadata', {}).get('_index')
                    if idx is not None:
                        selected_indices = [idx] if isinstance(idx, int) else idx
                        break

        # Extract value using indices
        selected_value, selected_parent = self._extract_by_indices(data, schema, selected_indices)

        context.logger.debug(f"Selection indices: {selected_indices}, value: {type(selected_value)}")

        return {
            "selected_indices": selected_indices,
            "selected_value": selected_value,
            "selected_parent": selected_parent,
            "retry_requested": False,
            "retry_feedback": "",
            "retry_groups": [],
            "jump_back_requested": False,
            "jump_back_target": ""
        }
