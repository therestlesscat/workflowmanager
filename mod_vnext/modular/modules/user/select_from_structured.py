"""
Select from Structured Data Module - Display hierarchical data and let user select
"""

from typing import Dict, Any, List, Optional
from engine.module_interface import (
    InteractiveModule, ModuleInput, ModuleOutput, ModuleExecutionError,
    InteractionType, InteractionRequest, InteractionResponse, SelectOption
)


class SelectFromStructuredModule(InteractiveModule):
    """
    Module for displaying structured hierarchical data and collecting user selection.

    Generic module that works with any two-level hierarchical structure (parent -> children).

    Inputs:
        - data: Structured data object containing the hierarchical array
        - parent_array_key: Key name for parent array in data (e.g., "aesthetic_concepts", "products")
        - child_array_key: Key name for child array in each parent (e.g., "ideas", "variants")
        - parent_display_fields: Array of field names to display for parent (e.g., ["title", "description"])
        - child_display_fields: Array of field names to display for each child (e.g., ["name", "price"])
        - prompt: Optional prompt text (default: "Select an item")

    Outputs:
        - selected_parent: The selected parent object
        - selected_child: The selected child object
        - parent_index: Index of selected parent (0-based)
        - child_index: Index of selected child within parent (0-based)
    """

    @property
    def module_id(self) -> str:
        return "user.select_from_structured"

    @property
    def inputs(self) -> List[ModuleInput]:
        return [
            ModuleInput(
                name="data",
                type="object",
                required=True,
                description="Structured data object containing the hierarchical array"
            ),
            ModuleInput(
                name="parent_array_key",
                type="string",
                required=True,
                description="Key name for parent array in data (e.g., 'aesthetic_concepts')"
            ),
            ModuleInput(
                name="child_array_key",
                type="string",
                required=True,
                description="Key name for child array in each parent (e.g., 'ideas')"
            ),
            ModuleInput(
                name="parent_display_fields",
                type="array",
                required=True,
                description="Array of field names to display for parent items"
            ),
            ModuleInput(
                name="child_display_fields",
                type="array",
                required=True,
                description="Array of field names to display for child items"
            ),
            ModuleInput(
                name="prompt",
                type="string",
                required=False,
                default="Select an item",
                description="Prompt text for user"
            ),
            ModuleInput(
                name="parent_summary_field",
                type="string",
                required=False,
                default=None,
                description="Field name for parent summary (displayed with highlight)"
            ),
            ModuleInput(
                name="child_summary_field",
                type="string",
                required=False,
                default=None,
                description="Field name for child summary (displayed with highlight)"
            )
        ]

    @property
    def outputs(self) -> List[ModuleOutput]:
        return [
            ModuleOutput(
                name="retry_requested",
                type="boolean",
                description="Whether user requested to retry"
            ),
            ModuleOutput(
                name="selected_parent",
                type="object",
                description="The selected parent object"
            ),
            ModuleOutput(
                name="selected_child",
                type="object",
                description="The selected child object"
            ),
            ModuleOutput(
                name="parent_index",
                type="number",
                description="Index of selected parent (0-based)"
            ),
            ModuleOutput(
                name="child_index",
                type="number",
                description="Index of selected child within parent (0-based)"
            )
        ]

    def requires_interaction(self) -> bool:
        """This module always requires user interaction"""
        return True

    def get_interaction_request(
        self,
        inputs: Dict[str, Any],
        context
    ) -> Optional[InteractionRequest]:
        """Build the interaction request for structured selection"""
        import json as json_module

        data = inputs['data']
        prompt = self.get_input_value(inputs, 'prompt')
        parent_array_key = inputs['parent_array_key']
        child_array_key = inputs['child_array_key']
        parent_display_fields = inputs['parent_display_fields']
        child_display_fields = inputs['child_display_fields']
        parent_summary_field = self.get_input_value(inputs, 'parent_summary_field')
        child_summary_field = self.get_input_value(inputs, 'child_summary_field')

        # Parse data if string
        if isinstance(data, str):
            data = json_module.loads(data)

        parent_items = data.get(parent_array_key, [])

        # Build flat list with parent context
        all_children = []
        select_options = []

        for parent_idx, parent_item in enumerate(parent_items):
            children = parent_item.get(child_array_key, [])
            for child_idx, child_item in enumerate(children):
                all_children.append({
                    'parent_idx': parent_idx,
                    'child_idx': child_idx,
                    'parent': parent_item,
                    'child': child_item
                })

                # Build label from child display fields
                child_label_parts = []
                if child_summary_field and child_summary_field in child_item:
                    child_label_parts.append(child_item[child_summary_field])
                for field in child_display_fields:
                    if field != child_summary_field and field in child_item and child_item[field]:
                        child_label_parts.append(str(child_item[field]))

                # Build description from parent
                parent_desc_parts = []
                if parent_summary_field and parent_summary_field in parent_item:
                    parent_desc_parts.append(f"Parent: {parent_item[parent_summary_field]}")

                select_options.append(SelectOption(
                    id=f"{parent_idx}_{child_idx}",
                    label=" | ".join(child_label_parts[:2]) if child_label_parts else f"Item {len(select_options)+1}",
                    description=" | ".join(parent_desc_parts) if parent_desc_parts else "",
                    metadata={
                        "parent_idx": parent_idx,
                        "child_idx": child_idx,
                        "parent": parent_item,
                        "child": child_item,
                        "_index": len(all_children) - 1
                    }
                ))

        # Add retry option
        select_options.append(SelectOption(
            id="retry",
            label="Retry generation",
            description="Generate new options",
            metadata={"is_retry": True}
        ))

        return InteractionRequest(
            interaction_type=InteractionType.SELECT_FROM_STRUCTURED,
            interaction_id=f"structured_select_{id(self)}",
            prompt=prompt,
            title=prompt,
            options=select_options,
            display_data={
                "parent_array_key": parent_array_key,
                "child_array_key": child_array_key,
                "parent_display_fields": parent_display_fields,
                "child_display_fields": child_display_fields,
                "parent_summary_field": parent_summary_field,
                "child_summary_field": child_summary_field,
                "all_children": all_children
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
        """Execute with the user's selection response"""
        if response.cancelled:
            raise ModuleExecutionError(
                self.module_id,
                "User cancelled selection",
                None
            )

        # Check for retry
        if response.retry_requested:
            return {
                "retry_requested": True,
                "retry_feedback": response.retry_feedback or "",
                "selected_parent": None,
                "selected_child": None,
                "parent_index": -1,
                "child_index": -1
            }

        # Get selected option
        if response.selected_options:
            sel_opt = response.selected_options[0]
            metadata = sel_opt.get('metadata', {})

            if metadata.get('is_retry'):
                return {
                    "retry_requested": True,
                    "retry_feedback": "",
                    "selected_parent": None,
                    "selected_child": None,
                    "parent_index": -1,
                    "child_index": -1
                }

            return {
                "retry_requested": False,
                "selected_parent": metadata.get('parent'),
                "selected_child": metadata.get('child'),
                "parent_index": metadata.get('parent_idx', 0),
                "child_index": metadata.get('child_idx', 0)
            }

        # Fallback
        return {
            "retry_requested": False,
            "selected_parent": None,
            "selected_child": None,
            "parent_index": 0,
            "child_index": 0
        }
