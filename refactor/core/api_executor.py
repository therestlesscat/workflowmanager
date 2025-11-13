"""
API Executor - Unified API call execution module

Handles all API interaction patterns:
- Building response format schemas
- Making API calls with cancellation support
- Parsing responses
- Retry logic (inherited from provider)

Extracted from common patterns in all step classes.
"""

from typing import Dict, Any, Optional, List
import threading
from utils.json_utils import parse_json_response


class APIExecutor:
    """Handles API calls with schema building and response parsing."""

    def __init__(self, ai_provider: Any, cancel_event: Optional[threading.Event] = None):
        """
        Initialize API executor.

        Args:
            ai_provider: AI provider instance (OpenAI/Claude)
            cancel_event: Optional cancellation event
        """
        self.ai_provider = ai_provider
        self.cancel_event = cancel_event

    def execute(
        self,
        prompt: str,
        system_message: str = None,
        response_format: Optional[Dict] = None,
        include_image: Optional[tuple] = None
    ) -> Dict:
        """
        Execute an API call with prompt and optional image.

        Args:
            prompt: The prompt text
            system_message: Optional system message (default: generic creative AI)
            response_format: Optional JSON schema for structured output
            include_image: Optional tuple of (base64_string, image_format)

        Returns:
            Parsed JSON response

        Raises:
            KeyboardInterrupt: If cancelled
            Exception: On API errors
        """
        # Default system message
        if system_message is None:
            system_message = "You are an AI that helps generate creative content based on user selections. Always respond with valid JSON format."

        # Build messages
        if include_image:
            # Multimodal message with image
            base64_str, image_format = include_image
            user_message = {
                "role": "user",
                "content": [
                    {"type": "text", "text": prompt},
                    {
                        "type": "image_url",
                        "image_url": {
                            "url": f"data:image/{image_format};base64,{base64_str}"
                        }
                    }
                ]
            }
        else:
            # Text-only message
            user_message = {"role": "user", "content": prompt}

        messages = [
            {"role": "system", "content": system_message},
            user_message
        ]

        # Make API call
        content_str = self.ai_provider.call_api(
            messages,
            response_format=response_format,
            cancel_event=self.cancel_event
        )

        # Parse and return
        return parse_json_response(content_str)

    @staticmethod
    def build_simple_schema(
        schema_name: str,
        properties: Dict[str, Dict],
        required: List[str] = None
    ) -> Dict:
        """
        Build a simple JSON schema for structured output.

        Args:
            schema_name: Name of the schema
            properties: Dict of {field_name: {type, maxLength, etc.}}
            required: List of required field names (defaults to all properties)

        Returns:
            Complete JSON schema for OpenAI response_format
        """
        if required is None:
            required = list(properties.keys())

        return {
            "type": "json_schema",
            "json_schema": {
                "name": schema_name,
                "strict": True,
                "schema": {
                    "type": "object",
                    "properties": properties,
                    "required": required,
                    "additionalProperties": False
                }
            }
        }

    @staticmethod
    def build_nested_schema(
        schema_name: str,
        root_properties: Dict[str, Any],
        root_required: List[str] = None
    ) -> Dict:
        """
        Build a nested JSON schema with complex objects.

        Args:
            schema_name: Name of the schema
            root_properties: Dict of properties (can include nested objects)
            root_required: List of required root field names

        Returns:
            Complete JSON schema for OpenAI response_format
        """
        if root_required is None:
            root_required = list(root_properties.keys())

        return {
            "type": "json_schema",
            "json_schema": {
                "name": schema_name,
                "strict": True,
                "schema": {
                    "type": "object",
                    "properties": root_properties,
                    "required": root_required,
                    "additionalProperties": False
                }
            }
        }

    @staticmethod
    def build_prompts_schema_with_limits(
        model_configs: Dict[str, Dict],
        selected_models: List[str] = None
    ) -> Dict:
        """
        Build schema for image/video prompts with character limits.

        Pattern used by Steps 2 and 3.

        Args:
            model_configs: Dict of {model_key: {max_length: int, ...}}
            selected_models: Optional list of models to include (defaults to all)

        Returns:
            JSON schema with maxLength constraints
        """
        if selected_models is None:
            selected_models = list(model_configs.keys())

        properties = {}
        for model_key in selected_models:
            model_config = model_configs.get(model_key, {})
            prop = {"type": "string"}

            # Add maxLength if specified
            if 'max_length' in model_config:
                prop["maxLength"] = model_config['max_length']

            properties[model_key] = prop

        return {
            "type": "json_schema",
            "json_schema": {
                "name": "prompts_response",
                "strict": True,
                "schema": {
                    "type": "object",
                    "properties": {
                        "prompts": {
                            "type": "object",
                            "properties": properties,
                            "required": list(properties.keys()),
                            "additionalProperties": False
                        }
                    },
                    "required": ["prompts"],
                    "additionalProperties": False
                }
            }
        }

    @staticmethod
    def extract_character_limits(
        model_configs: Dict[str, Dict],
        selected_models: List[str]
    ) -> Dict[str, int]:
        """
        Extract character limits for selected models.

        Args:
            model_configs: Dict of {model_key: {max_length: int, ...}}
            selected_models: List of model keys

        Returns:
            Dict of {model_key: max_length} for models with limits
        """
        limits = {}
        for model_key in selected_models:
            model_config = model_configs.get(model_key, {})
            if 'max_length' in model_config:
                limits[model_key] = model_config['max_length']
        return limits
