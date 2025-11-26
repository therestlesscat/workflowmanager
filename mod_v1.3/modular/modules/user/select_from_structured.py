"""
Select from Structured Data Module - Display hierarchical data and let user select
"""

from typing import Dict, Any, List
from engine.module_interface import Module, ModuleInput, ModuleOutput, ModuleExecutionError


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

    def execute(self, inputs: Dict[str, Any], context) -> Dict[str, Any]:
        """Execute structured selection"""
        try:
            data = inputs['data']
            prompt = self.get_input_value(inputs, 'prompt')
            parent_array_key = inputs['parent_array_key']
            child_array_key = inputs['child_array_key']
            parent_display_fields = inputs['parent_display_fields']
            child_display_fields = inputs['child_display_fields']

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
                    context.logger.info(f"Parent Item {parent_idx + 1}:")
                    # Display parent fields (skip fields that don't exist or are empty)
                    for field_name in parent_display_fields:
                        if field_name in parent and parent[field_name]:
                            value = parent[field_name]
                            # Format field name nicely
                            display_name = field_name.replace('_', ' ').title()
                            context.logger.info(f"  {display_name}: {value}")
                    context.logger.info("")

                # Display child
                context.logger.info(f"  {i}.")
                for field_name in child_display_fields:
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
