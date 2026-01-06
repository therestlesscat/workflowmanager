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

Addons can enhance selections with additional metadata (colors, scores, etc.):
- addons.usage_history: Track when options were last used
- addons.compatibility: Calculate tag-based compatibility scores

Server sends raw data + schema + addon_data to TUI.
TUI displays according to schema, applies addon colors, returns indices only.
Workflow uses indices to access original raw data.
"""

import uuid6
from typing import Dict, Any, List, Optional
from engine.module_interface import (
    InteractiveModule, ModuleInput, ModuleOutput, ModuleExecutionError,
    InteractionType, InteractionRequest, InteractionResponse, SelectOption
)
from modules.addons import AddonRegistry


class SelectModule(InteractiveModule):
    """
    Unified selection module using JSON Schema with display hints.

    Inputs:
        - data: Raw data to select from
        - schema: JSON Schema with display hints
        - prompt: Prompt text for user
        - multi_select: Allow multiple selections (default: false)
        - mode: "select" (default) or "review" (shows all, allows retry)

    Addons (configured in step.json, not as inputs):
        - addons.usage_history: Track option usage
        - addons.compatibility: Show tag-based compatibility

    Outputs:
        - selected_indices: Array of indices/keys representing selection
          Examples:
          - [0, 2] for selecting items 0 and 2 from flat array
          - ["sora", "midjourney"] for selecting keys from object
          - [["planned", 0], ["detected", 1]] for multi-source selection
          - [0, 1] for nested [parent_idx, child_idx]
    """

    def __init__(self):
        super().__init__()
        self._addon_configs = []  # Set by workflow processor from step.json
        self._items_for_addons = []  # Items extracted for addon processing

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
                name="selected_data",
                type="array",
                description="The actual selected items (with all fields including tags)"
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

    def set_addon_configs(self, addon_configs: List[Dict[str, Any]]) -> None:
        """Set addon configurations from step.json. Called by workflow processor."""
        self._addon_configs = addon_configs or []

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

        # Extract flat list of items for addon processing
        self._items_for_addons = self._extract_items_for_addons(data, schema)

        # Process addons and embed addon_data into each item
        if self._addon_configs and self._items_for_addons:
            self._embed_addon_data(data, schema, inputs, context)

        # Determine interaction type based on mode
        if mode == "review":
            interaction_type = InteractionType.REVIEW_GROUPED
        else:
            interaction_type = InteractionType.SELECT_FROM_STRUCTURED

        return InteractionRequest(
            interaction_type=interaction_type,
            interaction_id=f"select_{uuid6.uuid7().hex}",
            prompt=prompt,
            title=prompt,
            options=[],  # TUI will build options from data + schema
            extra_options=[],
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

    def _extract_items_for_addons(
        self,
        data: Any,
        schema: Dict[str, Any]
    ) -> List[Dict[str, Any]]:
        """
        Extract flat list of selectable items from data based on schema.
        Used for addon processing.
        """
        items = []
        schema_type = schema.get('type')

        if schema_type == 'array':
            # Root is array - items are direct elements
            if isinstance(data, list):
                for item in data:
                    if isinstance(item, dict):
                        items.append(item)
                    else:
                        items.append({'value': item})

        elif schema_type == 'object':
            properties = schema.get('properties', {})
            additional_props = schema.get('additionalProperties', {})
            is_root_selectable = schema.get('selectable', False)

            # Object with dynamic keys (additionalProperties)
            if is_root_selectable and additional_props and isinstance(data, dict):
                for key, item_data in data.items():
                    if isinstance(item_data, dict):
                        items.append(item_data)
                    else:
                        items.append({'key': key, 'value': item_data})

            # Check properties for selectable arrays
            for key, prop_schema in properties.items():
                if prop_schema.get('type') == 'array' and prop_schema.get('selectable'):
                    array_data = data.get(key, []) if isinstance(data, dict) else []
                    for item in array_data:
                        if isinstance(item, dict):
                            items.append(item)
                        else:
                            items.append({'value': item})

        return items

    def _embed_addon_data(
        self,
        data: Any,
        schema: Dict[str, Any],
        inputs: Dict[str, Any],
        context: Any
    ) -> None:
        """
        Process all configured addons and embed results directly into data items.

        Each item gets an '_addon' field containing merged addon results.
        Later addons in the list override earlier ones for conflicting keys (e.g., 'color').

        Example result in each item:
            item['_addon'] = {
                'last_used': '2024-01-15T10:30:00',
                'score': 85,
                'color': '#00FF00'  # From last addon that set color
            }
        """
        # Build index mapping from items_for_addons back to actual data items
        # This handles different data structures (flat array, object with arrays, etc.)
        item_refs = self._get_item_references(data, schema)

        for addon_config in self._addon_configs:
            addon_id = addon_config.get('addon_id')
            addon_inputs = addon_config.get('inputs', {})

            addon = AddonRegistry.create(addon_id)
            if not addon:
                continue

            # Resolve any state references in addon inputs
            resolved_inputs = self._resolve_addon_inputs(addon_inputs, inputs, context)

            # Process addon - returns {index: addon_result}
            try:
                result = addon.process(
                    self._items_for_addons,
                    resolved_inputs,
                    context
                )
                if result:
                    # Embed addon results into each item
                    for idx, addon_result in result.items():
                        if idx < len(item_refs):
                            item = item_refs[idx]
                            if isinstance(item, dict):
                                if '_addon' not in item:
                                    item['_addon'] = {}
                                # Merge addon result - later addons override earlier
                                item['_addon'].update(addon_result)
            except Exception as e:
                # Log but don't fail on addon errors
                if hasattr(context, 'logger'):
                    context.logger.warning(f"Addon {addon_id} failed: {e}")

    def _get_item_references(
        self,
        data: Any,
        schema: Dict[str, Any]
    ) -> List[Dict[str, Any]]:
        """
        Get references to actual data items (not copies) for embedding addon data.
        Returns list of item references in same order as _items_for_addons.
        """
        refs = []
        schema_type = schema.get('type')

        if schema_type == 'array':
            # Root is array - items are direct elements
            if isinstance(data, list):
                for item in data:
                    if isinstance(item, dict):
                        refs.append(item)

        elif schema_type == 'object':
            properties = schema.get('properties', {})
            additional_props = schema.get('additionalProperties', {})
            is_root_selectable = schema.get('selectable', False)

            # Object with dynamic keys (additionalProperties)
            if is_root_selectable and additional_props and isinstance(data, dict):
                for key, item_data in data.items():
                    if isinstance(item_data, dict):
                        refs.append(item_data)

            # Check properties for selectable arrays
            for key, prop_schema in properties.items():
                if prop_schema.get('type') == 'array' and prop_schema.get('selectable'):
                    array_data = data.get(key, []) if isinstance(data, dict) else []
                    for item in array_data:
                        if isinstance(item, dict):
                            refs.append(item)

        return refs

    def _resolve_addon_inputs(
        self,
        addon_inputs: Dict[str, Any],
        module_inputs: Dict[str, Any],
        context: Any
    ) -> Dict[str, Any]:
        """
        Prepare addon inputs for processing.

        Note: Jinja2 expressions in addon configs are now pre-resolved by the workflow processor.
        This method handles the 'source' → 'source_resolved' mapping for the compatibility addon.
        """
        resolved = dict(addon_inputs)

        # Handle 'source' field for compatibility addon
        # After Jinja2 resolution, 'source' contains the actual data (not a template)
        if 'source' in resolved:
            source_data = resolved['source']

            # Handle array of sources or single source
            if isinstance(source_data, list):
                # Multiple sources - aggregate all values
                all_resolved = []
                for item in source_data:
                    if item:
                        if isinstance(item, list):
                            all_resolved.extend(item)
                        else:
                            all_resolved.append(item)
                resolved['source_resolved'] = all_resolved
            else:
                # Single source - wrap in list if it's a dict
                if isinstance(source_data, dict):
                    resolved['source_resolved'] = [source_data]
                else:
                    resolved['source_resolved'] = source_data or []

        return resolved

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

        # Re-extract items for addon callbacks (module instance may be fresh)
        data = inputs.get('data')
        schema = inputs.get('schema', {})
        if data and schema:
            self._items_for_addons = self._extract_items_for_addons(data, schema)

        # Run addon on_selection callbacks
        self._run_addon_on_selection(selected_indices, inputs, context)

        # Extract selected data from indices
        multi_select = self.get_input_value(inputs, 'multi_select')
        selected_data = self._extract_selected_data(data, schema, selected_indices, multi_select)

        if hasattr(context, 'logger'):
            context.logger.debug(f"Selection indices: {selected_indices}")

        return {
            "selected_indices": selected_indices,
            "selected_data": selected_data,
            "retry_requested": False,
            "retry_feedback": "",
            "retry_groups": [],
            "jump_back_requested": False,
            "jump_back_target": ""
        }

    def _run_addon_on_selection(
        self,
        selected_indices: List[int],
        inputs: Dict[str, Any],
        context: Any
    ) -> None:
        """Run on_selection callback for all addons."""
        if not self._addon_configs or not self._items_for_addons:
            return

        # Convert indices to item indices for flat array
        # For flat arrays, selected_indices might be [0, 1] or [[0], [1]]
        flat_indices = []
        for idx in selected_indices:
            if isinstance(idx, list):
                # Nested index - take first element for flat item lookup
                flat_indices.append(idx[0] if idx else 0)
            elif isinstance(idx, int):
                flat_indices.append(idx)

        for addon_config in self._addon_configs:
            addon_id = addon_config.get('addon_id')
            addon_inputs = addon_config.get('inputs', {})

            addon = AddonRegistry.create(addon_id)
            if not addon:
                continue

            resolved_inputs = self._resolve_addon_inputs(addon_inputs, inputs, context)

            try:
                addon.on_selection(
                    flat_indices,
                    self._items_for_addons,
                    resolved_inputs,
                    context
                )
            except Exception as e:
                if hasattr(context, 'logger'):
                    context.logger.warning(f"Addon {addon_id} on_selection failed: {e}")

    def _extract_selected_data(
        self,
        data: Any,
        schema: Dict[str, Any],
        selected_indices: List,
        multi_select: bool = True
    ) -> Any:
        """
        Extract the actual selected items from data based on indices.

        Args:
            data: The original data (array or object)
            schema: JSON Schema describing the data structure
            selected_indices: List of indices/keys from user selection
            multi_select: If False and single item selected, return object instead of array

        Returns:
            For multi_select=True: List of selected item dicts
            For multi_select=False with single selection: Single item dict
        """
        if not selected_indices or not data:
            return [] if multi_select else None

        schema_type = schema.get('type')

        # Dispatch to appropriate extractor based on schema type
        if schema_type == 'array' and isinstance(data, list):
            selected_items = self._extract_from_array(data, selected_indices)
        elif schema_type == 'object' and isinstance(data, dict):
            selected_items = self._extract_from_object(data, selected_indices)
        else:
            selected_items = []

        # For single-select, return single object instead of array
        if not multi_select and len(selected_items) == 1:
            return selected_items[0]

        return selected_items

    def _extract_from_array(self, data: List, selected_indices: List) -> List:
        """
        Extract items from array data based on indices.

        Args:
            data: Source array
            selected_indices: List of indices (can be [idx] or idx format)

        Returns:
            List of selected items with _addon fields removed
        """
        selected_items = []

        for idx in selected_indices:
            # Handle both [idx] and idx formats
            actual_idx = idx[0] if isinstance(idx, list) else idx

            if isinstance(actual_idx, int) and 0 <= actual_idx < len(data):
                item = self._clean_item(data[actual_idx])
                selected_items.append(item)

        return selected_items

    def _extract_from_object(self, data: Dict, selected_indices: List) -> List:
        """
        Extract items from object data based on keys or nested paths.

        Args:
            data: Source object/dict
            selected_indices: List of keys (str) or nested paths ([key, idx])

        Returns:
            List of selected items with _addon fields removed
        """
        selected_items = []

        for idx in selected_indices:
            item = self._extract_object_item(data, idx)
            if item is not None:
                selected_items.append(item)

        return selected_items

    def _extract_object_item(self, data: Dict, idx: Any) -> Any:
        """
        Extract a single item from object data.

        Args:
            data: Source object/dict
            idx: Key (str) or nested path ([key, sub_idx])

        Returns:
            Cleaned item or None if not found
        """
        if isinstance(idx, str):
            # Direct key selection
            if idx in data:
                return self._clean_item(data[idx])
        elif isinstance(idx, list) and len(idx) >= 2:
            # Nested selection [key, index]
            key, sub_idx = idx[0], idx[1]
            if key in data and isinstance(data[key], list):
                if 0 <= sub_idx < len(data[key]):
                    return self._clean_item(data[key][sub_idx])
        return None

    def _clean_item(self, item: Any) -> Any:
        """
        Remove internal _addon field from item if present.

        Args:
            item: Item to clean

        Returns:
            Item with _addon removed (if dict), otherwise unchanged
        """
        if isinstance(item, dict):
            return {k: v for k, v in item.items() if k != '_addon'}
        return item
