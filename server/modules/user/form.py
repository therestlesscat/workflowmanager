"""
Form Module - Schema-driven form input for structured user data

This module handles form-based user input using JSON Schema to define form structure.
Primary use case: Complex multi-field input that would be cumbersome as individual
text inputs or selections.

The form_schema defines:
- Form fields with types (text, number, select, etc.)
- Field labels and descriptions
- Validation rules
- Default values
- Field grouping for UI layout

Clients render the form according to the schema and return structured form_data.
Server receives the complete form submission as a single object.
"""

import uuid6
from typing import Dict, Any, List, Optional
from engine.module_interface import (
    InteractiveModule, ModuleInput, ModuleOutput, ModuleExecutionError,
    InteractionType, InteractionRequest, InteractionResponse
)


class FormModule(InteractiveModule):
    """
    Form-based input module using JSON Schema.

    Inputs:
        - form_schema: JSON Schema defining form structure and validation
        - form_type: Form type identifier for client-side form selection
        - prompt: Prompt/title for the form
        - defaults: Default values for form fields
        - data: Additional data to pass to the client for form rendering

    Outputs:
        - form_data: The submitted form data as a dict

    Example form_schema:
        {
            "type": "object",
            "properties": {
                "idea_type": {
                    "type": "string",
                    "title": "Idea Type",
                    "enum": ["artist", "technique", "vibe"],
                    "description": "What type of creative direction?"
                },
                "description": {
                    "type": "string",
                    "title": "Description",
                    "description": "Describe your creative vision"
                },
                "style_weight": {
                    "type": "number",
                    "title": "Style Weight",
                    "minimum": 0,
                    "maximum": 100,
                    "default": 50
                }
            },
            "required": ["idea_type"]
        }
    """

    @property
    def module_id(self) -> str:
        return "user.form"

    @property
    def inputs(self) -> List[ModuleInput]:
        return [
            ModuleInput(
                name="form_schema",
                type="object",
                required=True,
                description="JSON Schema defining form structure and validation"
            ),
            ModuleInput(
                name="form_type",
                type="string",
                required=False,
                default="generic",
                description="Form type identifier for client-side form selection"
            ),
            ModuleInput(
                name="prompt",
                type="string",
                required=False,
                default="Please fill out the form",
                description="Prompt/title for the form"
            ),
            ModuleInput(
                name="defaults",
                type="object",
                required=False,
                default={},
                description="Default values for form fields"
            ),
            ModuleInput(
                name="data",
                type="object",
                required=False,
                default={},
                description="Additional data passed to client for form rendering"
            )
        ]

    @property
    def outputs(self) -> List[ModuleOutput]:
        return [
            ModuleOutput(
                name="form_data",
                type="object",
                description="The submitted form data"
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
        form_schema = inputs.get('form_schema', {})
        form_type = self.get_input_value(inputs, 'form_type')
        prompt = self.get_input_value(inputs, 'prompt')
        defaults = self.get_input_value(inputs, 'defaults') or {}
        data = self.get_input_value(inputs, 'data') or {}

        return InteractionRequest(
            interaction_type=InteractionType.FORM_INPUT,
            interaction_id=f"form_{uuid6.uuid7().hex}",
            prompt=prompt,
            title=prompt,
            form_schema=form_schema,
            form_type=form_type,
            form_defaults=defaults,
            display_data=data,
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
        """Process form response."""
        # Handle cancellation
        if response.cancelled:
            raise ModuleExecutionError(
                self.module_id,
                "User cancelled form input",
                None
            )

        # Get form data from response
        form_data = response.form_data or {}

        # Validate form data against schema if needed
        form_schema = inputs.get('form_schema', {})
        if form_schema:
            self._validate_form_data(form_data, form_schema, context)

        if hasattr(context, 'logger'):
            context.logger.debug(f"Form submitted with {len(form_data)} fields")

        return {
            "form_data": form_data
        }

    def _validate_form_data(
        self,
        form_data: Dict[str, Any],
        form_schema: Dict[str, Any],
        context
    ) -> None:
        """
        Validate form data against schema.

        Only validates required fields - full JSON Schema validation is
        handled by the client before submission.
        """
        required = form_schema.get('required', [])
        properties = form_schema.get('properties', {})

        missing = []
        for field in required:
            if field not in form_data or form_data[field] is None:
                field_title = properties.get(field, {}).get('title', field)
                missing.append(field_title)

        if missing:
            raise ModuleExecutionError(
                self.module_id,
                f"Missing required fields: {', '.join(missing)}",
                None
            )
