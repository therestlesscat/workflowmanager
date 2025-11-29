"""
Select from Structured Data Module - Display hierarchical data and let user select
"""

from typing import Dict, Any, List, Optional
from engine.module_interface import (
    Module, ModuleInput, ModuleOutput, ModuleExecutionError,
    InteractionType, InteractionRequest, InteractionResponse, SelectOption
)


# ANSI color codes for summary highlighting
class Colors:
    RESET = '\033[0m'
    # Foreground colors
    BLACK = '\033[30m'
    RED = '\033[31m'
    GREEN = '\033[32m'
    YELLOW = '\033[33m'
    BLUE = '\033[34m'
    MAGENTA = '\033[35m'
    CYAN = '\033[36m'
    WHITE = '\033[37m'
    # Bright foreground colors
    BRIGHT_BLACK = '\033[90m'
    BRIGHT_RED = '\033[91m'
    BRIGHT_GREEN = '\033[92m'
    BRIGHT_YELLOW = '\033[93m'
    BRIGHT_BLUE = '\033[94m'
    BRIGHT_MAGENTA = '\033[95m'
    BRIGHT_CYAN = '\033[96m'
    BRIGHT_WHITE = '\033[97m'

    @classmethod
    def get(cls, color_name: str) -> str:
        """Get color code by name, returns RESET if not found"""
        return getattr(cls, color_name.upper(), cls.RESET)


class SelectFromStructuredModule(Module):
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
                name="show_parent_separator",
                type="boolean",
                required=False,
                default=True,
                description="Whether to show a separator line between parent items"
            ),
            ModuleInput(
                name="parent_separator_char",
                type="string",
                required=False,
                default="-",
                description="Character to use for parent separator"
            ),
            ModuleInput(
                name="parent_separator_length",
                type="number",
                required=False,
                default=60,
                description="Length of parent separator line"
            ),
            ModuleInput(
                name="parent_summary_field",
                type="string",
                required=False,
                default=None,
                description="Field name for parent summary (displayed with highlight color)"
            ),
            ModuleInput(
                name="child_summary_field",
                type="string",
                required=False,
                default=None,
                description="Field name for child summary (displayed with highlight color)"
            ),
            ModuleInput(
                name="summary_highlight_color",
                type="string",
                required=False,
                default="BRIGHT_CYAN",
                description="Color name for summary highlighting (e.g., CYAN, BRIGHT_YELLOW, GREEN)"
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

    def execute(self, inputs: Dict[str, Any], context) -> Dict[str, Any]:
        """Execute structured selection"""
        try:
            data = inputs['data']
            prompt = self.get_input_value(inputs, 'prompt')
            parent_array_key = inputs['parent_array_key']
            child_array_key = inputs['child_array_key']
            parent_display_fields = inputs['parent_display_fields']
            child_display_fields = inputs['child_display_fields']
            show_parent_separator = self.get_input_value(inputs, 'show_parent_separator')
            parent_separator_char = self.get_input_value(inputs, 'parent_separator_char')
            parent_separator_length = self.get_input_value(inputs, 'parent_separator_length')
            parent_summary_field = self.get_input_value(inputs, 'parent_summary_field')
            child_summary_field = self.get_input_value(inputs, 'child_summary_field')
            summary_highlight_color = self.get_input_value(inputs, 'summary_highlight_color')

            # Get the color code for summary highlighting
            highlight_color = Colors.get(summary_highlight_color) if summary_highlight_color else Colors.RESET

            # Parse data if it's a JSON string
            if isinstance(data, str):
                import json
                data = json.loads(data)

            # Extract parent array
            parent_items = data.get(parent_array_key, [])

            if not parent_items:
                raise ModuleExecutionError(
                    self.module_id,
                    f"No '{parent_array_key}' found in data",
                    None
                )

            # Build flat list of all children with their parent context
            all_children = []
            for parent_idx, parent_item in enumerate(parent_items):
                children = parent_item.get(child_array_key, [])
                for child_idx, child_item in enumerate(children):
                    all_children.append({
                        'parent_idx': parent_idx,
                        'child_idx': child_idx,
                        'parent': parent_item,
                        'child': child_item
                    })

            # Display all children with hierarchical structure
            context.logger.info("")
            context.logger.info(prompt)
            context.logger.info("=" * 80)
            context.logger.info("")

            for i, item in enumerate(all_children, 1):
                parent = item['parent']
                child = item['child']
                parent_idx = item['parent_idx']
                child_idx = item['child_idx']

                # Display parent header (only on first child of each parent)
                if child_idx == 0:
                    # Show separator between parent items (not before the first one)
                    if show_parent_separator and parent_idx > 0:
                        context.logger.info(parent_separator_char * int(parent_separator_length))
                        context.logger.info("")

                    context.logger.info(f"Aesthetic {parent_idx + 1}:")

                    # Display parent summary first if configured (with highlight)
                    if parent_summary_field and parent_summary_field in parent and parent[parent_summary_field]:
                        summary_value = parent[parent_summary_field]
                        context.logger.info(f"  {highlight_color}► {summary_value}{Colors.RESET}")

                    # Display other parent fields (skip summary field and fields that don't exist or are empty)
                    for field_name in parent_display_fields:
                        # Skip the summary field since we displayed it first
                        if field_name == parent_summary_field:
                            continue
                        if field_name in parent and parent[field_name]:
                            value = parent[field_name]
                            # Format field name nicely
                            display_name = field_name.replace('_', ' ').title()
                            context.logger.info(f"  {display_name}: {value}")
                    context.logger.info("")

                # Display child
                context.logger.info(f"  {i}.")

                # Display child summary first if configured (with highlight)
                if child_summary_field and child_summary_field in child and child[child_summary_field]:
                    summary_value = child[child_summary_field]
                    context.logger.info(f"     {highlight_color}► {summary_value}{Colors.RESET}")

                # Display other child fields
                for field_name in child_display_fields:
                    # Skip the summary field since we displayed it first
                    if field_name == child_summary_field:
                        continue
                    if field_name in child and child[field_name]:
                        value = child[field_name]
                        # Format field name nicely
                        display_name = field_name.replace('_', ' ').title()
                        context.logger.info(f"     {display_name}: {value}")
                context.logger.info("")

            context.logger.info("=" * 80)

            # Get user selection
            while True:
                try:
                    # Use router if available, fallback to input()
                    prompt_text = f"Select item (1-{len(all_children)}), or 'r' to retry: "
                    if context.router:
                        selection = context.router.prompt(prompt_text).strip().lower()
                    else:
                        selection = input(prompt_text).strip().lower()

                    # Check if user wants to retry
                    if selection == 'r':
                        context.logger.info("Retry requested")
                        return {
                            "retry_requested": True,
                            "selected_parent": None,
                            "selected_child": None,
                            "parent_index": -1,
                            "child_index": -1
                        }

                    # Try to parse as number
                    try:
                        selected_index = int(selection) - 1
                        if 0 <= selected_index < len(all_children):
                            break
                        else:
                            context.logger.warning(f"Please enter a number between 1 and {len(all_children)}, or 'r' to retry")
                    except ValueError:
                        context.logger.warning(f"Please enter a number between 1 and {len(all_children)}, or 'r' to retry")

                except (EOFError, KeyboardInterrupt):
                    raise ModuleExecutionError(
                        self.module_id,
                        "User cancelled selection",
                        None
                    )

            # Get selected item
            selected_item = all_children[selected_index]
            selected_parent = selected_item['parent']
            selected_child = selected_item['child']
            parent_idx = selected_item['parent_idx']
            child_idx = selected_item['child_idx']

            context.logger.info(f"Selected item #{selected_index + 1}")

            return {
                "retry_requested": False,
                "selected_parent": selected_parent,
                "selected_child": selected_child,
                "parent_index": parent_idx,
                "child_index": child_idx
            }

        except ModuleExecutionError:
            raise
        except Exception as e:
            raise ModuleExecutionError(
                self.module_id,
                f"Failed to process selection: {str(e)}",
                e
            )
