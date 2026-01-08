"""
Form Module - Table-style input for data items with additional fields

This module presents data items in a table-like layout where:
- First column: Data rendered via SchemaRenderer (based on schema)
- Additional columns: Input fields for each item (based on schema.input_schema)

Primary use case: Collecting additional input for each item in a list,
such as adding style weights or preferences to each generated option.

The module uses the standard data+schema pattern:
- data: Array of items to display and collect input for
- schema: JSON Schema for rendering items, with nested input_schema for inputs

The input_schema is embedded within the schema object, allowing input fields
to be added to any schema definition. This makes the pattern reusable across
different interaction types.

Clients render the table and return form_data as an array matching the data indices.
"""

import uuid6
from typing import Dict, Any, List, Optional
from engine.module_interface import (
    InteractiveModule, ModuleInput, ModuleOutput, ModuleExecutionError,
    InteractionType, InteractionRequest, InteractionResponse
)


class FormModule(InteractiveModule):
    """
    Table-style input module using data+schema pattern.

    Inputs:
        - data: Array of items to display and collect input for
        - schema: JSON Schema for rendering items, with nested input_schema
        - prompt: Prompt/title for the form
        - form_type: Form type identifier for client-side rendering hints

    Outputs:
        - form_data: Array of input values, one dict per item (indexed by data position)

    Example:
        data: [
            {"name": "Abstract Art", "style": "modern"},
            {"name": "Impressionism", "style": "classic"}
        ]

        schema: {
            "type": "object",
            "properties": {
                "name": {"type": "string", "display": "title"},
                "style": {"type": "string", "display": "badge"}
            },
            "input_schema": {
                "type": "object",
                "properties": {
                    "weight": {
                        "type": "number",
                        "title": "Weight",
                        "minimum": 0,
                        "maximum": 100,
                        "default": 50
                    },
                    "mode": {
                        "type": "string",
                        "title": "Mode",
                        "enum": ["a", "b", "c"],
                        "default": "a"
                    }
                }
            }
        }

        Output form_data: [
            {"weight": 75, "mode": "a"},
            {"weight": 25, "mode": "b"}
        ]
    """

    @property
    def module_id(self) -> str:
        return "user.form"

    @property
    def inputs(self) -> List[ModuleInput]:
        return [
            ModuleInput(
                name="data",
                type="array",
                required=True,
                description="Array of items to display and collect input for"
            ),
            ModuleInput(
                name="schema",
                type="object",
                required=True,
                description="JSON Schema for rendering items, with nested input_schema for input fields"
            ),
            ModuleInput(
                name="prompt",
                type="string",
                required=False,
                default="Please fill out the form",
                description="Prompt/title for the form"
            ),
            ModuleInput(
                name="form_type",
                type="string",
                required=False,
                default="table",
                description="Form type identifier for client-side rendering hints"
            )
        ]

    @property
    def outputs(self) -> List[ModuleOutput]:
        return [
            ModuleOutput(
                name="form_data",
                type="array",
                description="Array of input values, one dict per item"
            )
        ]

    def requires_interaction(self) -> bool:
        return True

    def get_interaction_request(
        self,
        inputs: Dict[str, Any],
        context
    ) -> Optional[InteractionRequest]:
        """Build form interaction request."""
        data = inputs.get('data', [])
        schema = inputs.get('schema', {})
        prompt = self.get_input_value(inputs, 'prompt')
        form_type = self.get_input_value(inputs, 'form_type')

        # Extract input_schema from within schema
        input_schema = schema.get('input_schema', {})

        # Build defaults from input_schema for each item
        defaults = self._build_defaults(data, input_schema)

        return InteractionRequest(
            interaction_type=InteractionType.FORM_INPUT,
            interaction_id=f"form_{uuid6.uuid7().hex}",
            prompt=prompt,
            title=prompt,
            form_schema=input_schema,
            form_type=form_type,
            form_defaults=defaults,
            display_data={
                "data": data,
                "schema": schema
            },
            context={
                "module_id": self.module_id
            }
        )

    def _build_defaults(
        self,
        data: List[Any],
        input_schema: Dict[str, Any]
    ) -> List[Dict[str, Any]]:
        """Build default values for each item based on input_schema."""
        properties = input_schema.get('properties', {})
        item_defaults = {}

        # Extract defaults from schema
        for key, prop in properties.items():
            if 'default' in prop:
                item_defaults[key] = prop['default']

        # Create array of defaults, one per data item
        return [dict(item_defaults) for _ in data]

    def execute_with_response(
        self,
        inputs: Dict[str, Any],
        context,
        response: InteractionResponse
    ) -> Dict[str, Any]:
        """Process form response."""
        # Handle cancellation
        if response.cancelled:
            raise ModuleExecutionError(
                self.module_id,
                "User cancelled form input",
                None
            )

        # Get form data from response
        form_data = response.form_data

        # Ensure form_data is a list
        if isinstance(form_data, dict):
            # If it's a dict, it might be keyed by index - convert to list
            data = inputs.get('data', [])
            form_data = [form_data.get(str(i), {}) for i in range(len(data))]
        elif not isinstance(form_data, list):
            form_data = []

        # Validate each item against input_schema (nested in schema)
        schema = inputs.get('schema', {})
        input_schema = schema.get('input_schema', {})
        if input_schema:
            for i, item_data in enumerate(form_data):
                self._validate_item(item_data, input_schema, i, context)

        if hasattr(context, 'logger'):
            context.logger.debug(f"Form submitted with {len(form_data)} items")

        return {
            "form_data": form_data
        }

    def _validate_item(
        self,
        item_data: Dict[str, Any],
        input_schema: Dict[str, Any],
        index: int,
        context
    ) -> None:
        """Validate a single item's form data against input_schema."""
        required = input_schema.get('required', [])
        properties = input_schema.get('properties', {})

        missing = []
        for field in required:
            if field not in item_data or item_data[field] is None:
                field_title = properties.get(field, {}).get('title', field)
                missing.append(field_title)

        if missing:
            raise ModuleExecutionError(
                self.module_id,
                f"Item {index + 1}: Missing required fields: {', '.join(missing)}",
                None
            )
