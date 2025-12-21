"""
SelectFromStructuredStrategy - Handles selection from structured/hierarchical data.
"""

from typing import Any, List
from contracts import InteractionRequest, InteractionResponse
from .base import InteractionStrategy
from .mixins import SchemaRenderMixin, RetryableMixin
from ..colors import Colors


class SelectFromStructuredStrategy(InteractionStrategy, SchemaRenderMixin, RetryableMixin):
    """Strategy for handling select from structured data interactions."""

    def handle(self, request: InteractionRequest) -> InteractionResponse:
        """Handle selection from structured/hierarchical data."""
        try:
            display_data = request.display_data or {}
            retryable = display_data.get('retryable')

            # Check for schema-based format
            schema = display_data.get('schema')
            data = display_data.get('data')
            multi_select = display_data.get('multi_select', False)
            mode = display_data.get('mode', 'select')

            if schema and data:
                return self._handle_schema_based_select(request, data, schema, multi_select, mode)

            # Legacy format support
            return self._handle_legacy_structured(request, display_data, retryable)

        except (KeyboardInterrupt, EOFError):
            return InteractionResponse(
                interaction_id=request.interaction_id,
                cancelled=True
            )

    def _handle_schema_based_select(self, request: InteractionRequest, data: Any,
                                     schema: dict, multi_select: bool, mode: str) -> InteractionResponse:
        """Handle selection using JSON Schema with display hints."""
        display_data = request.display_data or {}
        retryable = display_data.get('retryable')

        # Configure template resolution based on resolver_schema
        self._set_resolver_context(request.resolver_schema)

        # Display title
        self._log("")
        self._log(request.title or request.prompt or "Make a selection")
        self._log("=" * 80)

        # Display data according to schema and collect selectable items
        selectable_items = self._display_schema_data(data, schema, multi_select)

        if not selectable_items:
            self._log_warning("No selectable items found in data.")
            return InteractionResponse(
                interaction_id=request.interaction_id,
                cancelled=True
            )

        self._log("")
        self._log("=" * 80)
        self._log("")

        # Display options
        shortcut_map = {}
        number_map = {}

        if retryable:
            if multi_select:
                self._log(f"Select items (e.g., '1 3 5' or '1,3,5' or '1-3')")
            else:
                self._log(f"Select 1-{len(selectable_items)}")

            self._log("")
            shortcut_map, numbered_options = self._display_retryable_options(retryable)
            number_map = self._display_retryable_numbered_options(
                numbered_options,
                len(selectable_items) + 1
            )
        else:
            if multi_select:
                self._log(f"Select items (e.g., '1 3 5' or '1,3,5' or '1-3')")
            else:
                self._log(f"Select 1-{len(selectable_items)}")

        self._log("")

        # Get user selection
        while True:
            user_input = self._prompt("> ").strip()

            # Check retryable options first
            if retryable:
                retryable_response = self._handle_retryable_input(
                    user_input, retryable, shortcut_map, number_map,
                    request.interaction_id
                )
                if retryable_response:
                    return retryable_response

            if not user_input:
                self._log_warning("Please make a selection.")
                continue

            # Parse selection
            try:
                if multi_select:
                    selected_indices = self._parse_multi_selection(user_input, len(selectable_items))
                else:
                    selection = int(user_input)
                    if selection < 1 or selection > len(selectable_items):
                        self._log_warning(f"Please enter a number between 1 and {len(selectable_items)}")
                        continue
                    selected_indices = [selection - 1]

                # Build response
                selected_data = []
                result_indices = []

                for idx in selected_indices:
                    item = selectable_items[idx]
                    selected_data.append(item['data'])
                    result_indices.append(item['indices'])

                # Flatten indices for single select
                if not multi_select and len(result_indices) == 1:
                    item_indices = result_indices[0]
                    if isinstance(item_indices, list):
                        result_indices = item_indices
                    else:
                        result_indices = [item_indices]

                return InteractionResponse(
                    interaction_id=request.interaction_id,
                    selected_indices=result_indices,
                    selected_options=[{
                        'metadata': {'indices': item['indices'], 'data': item['data']}
                    } for idx in selected_indices for item in [selectable_items[idx]]],
                    value=str(selected_indices)
                )

            except ValueError:
                self._log_warning("Invalid input. Please enter a number or valid selection.")

    def _handle_legacy_structured(self, request: InteractionRequest, display_data: dict, retryable: dict) -> InteractionResponse:
        """Handle legacy structured format with all_children."""
        all_children = display_data.get('all_children', [])
        parent_display_fields = display_data.get('parent_display_fields', [])
        child_display_fields = display_data.get('child_display_fields', [])
        parent_summary_field = display_data.get('parent_summary_field')
        child_summary_field = display_data.get('child_summary_field')

        # Fall back to list if no structured data
        if not all_children:
            from .select_list import SelectFromListStrategy
            list_strategy = SelectFromListStrategy(self.handler)
            return list_strategy.handle(request)

        # Display title
        self._log("")
        self._log(request.title or "Select an item")
        self._log("=" * 80)
        self._log("")

        # Track current parent for headers
        current_parent_idx = -1

        for i, item in enumerate(all_children, 1):
            parent = item.get('parent', {})
            child = item.get('child', {})
            parent_idx = item.get('parent_idx', 0)

            # Show parent header when entering new parent
            if parent_idx != current_parent_idx:
                current_parent_idx = parent_idx

                if parent_idx > 0:
                    self._log("")
                    self._log("-" * 60)
                    self._log("")

                self._log(f"{Colors.BOLD}Aesthetic {parent_idx + 1}:{Colors.RESET}")

                if parent_summary_field and parent_summary_field in parent and parent[parent_summary_field]:
                    self._log(f"  {Colors.BRIGHT_CYAN} {parent[parent_summary_field]}{Colors.RESET}")

                for field in parent_display_fields:
                    if field == parent_summary_field:
                        continue
                    if field in parent and parent[field]:
                        display_name = field.replace('_', ' ').title()
                        self._log(f"  {display_name}: {parent[field]}")
                self._log("")

            # Show child with number
            self._log(f"  {Colors.YELLOW}{i}.{Colors.RESET}")

            if child_summary_field and child_summary_field in child and child[child_summary_field]:
                self._log(f"     {Colors.BRIGHT_CYAN} {child[child_summary_field]}{Colors.RESET}")

            for field in child_display_fields:
                if field == child_summary_field:
                    continue
                if field in child and child[field]:
                    display_name = field.replace('_', ' ').title()
                    self._log(f"     {display_name}: {child[field]}")
            self._log("")

        self._log("=" * 80)
        self._log("")

        # Display options
        shortcut_map = {}
        number_map = {}

        if retryable:
            self._log(f"Select 1-{len(all_children)}")
            self._log("")
            shortcut_map, numbered_options = self._display_retryable_options(retryable)
            number_map = self._display_retryable_numbered_options(
                numbered_options,
                len(all_children) + 1
            )
        else:
            self._log(f"Select 1-{len(all_children)}")

        self._log("")

        # Get user selection
        while True:
            user_input = self._prompt("> ")

            if retryable:
                retryable_response = self._handle_retryable_input(
                    user_input, retryable, shortcut_map, number_map,
                    request.interaction_id
                )
                if retryable_response:
                    return retryable_response

            if not user_input:
                self._log_warning("Please select an option.")
                continue

            try:
                selection = int(user_input)

                if selection < 1 or selection > len(all_children):
                    self._log_warning(f"Please enter a number between 1 and {len(all_children)}")
                    continue

                idx = selection - 1
                opt = request.options[idx]

                return InteractionResponse(
                    interaction_id=request.interaction_id,
                    selected_indices=[idx],
                    selected_options=[{
                        "id": opt.id,
                        "label": opt.label,
                        "description": opt.description,
                        "metadata": opt.metadata
                    }],
                    value=opt.label
                )

            except ValueError:
                self._log_warning("Invalid input. Please enter a number.")

    def _parse_multi_selection(self, input_str: str, max_items: int) -> List[int]:
        """Parse multi-selection input."""
        indices = set()
        parts = input_str.replace(',', ' ').split()

        for part in parts:
            if '-' in part:
                try:
                    start, end = part.split('-')
                    start_idx = int(start) - 1
                    end_idx = int(end) - 1
                    for idx in range(start_idx, end_idx + 1):
                        if 0 <= idx < max_items:
                            indices.add(idx)
                except ValueError:
                    continue
            else:
                try:
                    idx = int(part) - 1
                    if 0 <= idx < max_items:
                        indices.add(idx)
                except ValueError:
                    continue

        return sorted(list(indices))
