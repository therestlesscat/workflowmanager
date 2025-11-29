"""
Unified LLM Call Module - Provider-agnostic API call module for workflows

This module provides a single interface for workflows to call any LLM provider.
The provider is selected at runtime based on the 'provider' input parameter.
"""

import json
from typing import Dict, Any, List
from engine.module_interface import Module, ModuleInput, ModuleOutput, ModuleExecutionError
from .base import Message
from .registry import ProviderRegistry


class LLMCallModule(Module):
    """
    Unified module for calling LLM APIs.

    This module abstracts away provider-specific details. Workflows specify
    a provider (openai, anthropic, etc.) and the module delegates to the
    appropriate provider implementation.

    Inputs:
        - provider: Provider ID ("openai", "anthropic", etc.)
        - model: Model identifier
        - messages: Array of message objects (role, content)
        - temperature: Generation temperature (optional)
        - max_tokens: Maximum tokens to generate (optional)
        - output_schema: JSON schema for structured output (optional)
        - reasoning_effort: For reasoning models (optional)
        - api_key: API key override (optional)
        - metadata: Optional metadata for logging

    Outputs:
        - response: Generated response (string or parsed JSON)
        - response_text: Raw text response
        - model: Model used
        - usage: Token usage information
    """

    @property
    def module_id(self) -> str:
        return "api.llm"

    @property
    def inputs(self) -> List[ModuleInput]:
        return [
            ModuleInput(
                name="provider",
                type="string",
                required=False,
                default="openai",
                description="LLM provider ID (openai, anthropic, etc.)"
            ),
            ModuleInput(
                name="model",
                type="string",
                required=False,
                default=None,
                description="Model identifier (uses ai_config.model if not specified)"
            ),
            ModuleInput(
                name="input",
                type=None,  # Accepts string or array
                required=True,
                description="Input for the API - string or messages array"
            ),
            ModuleInput(
                name="system",
                type="string",
                required=False,
                default=None,
                description="System message (optional)"
            ),
            ModuleInput(
                name="ai_config",
                type="object",
                required=False,
                default=None,
                description="AI configuration (model, temperature, max_tokens, etc.)"
            ),
            ModuleInput(
                name="temperature",
                type="number",
                required=False,
                default=None,
                description="Temperature override (uses ai_config if not specified)"
            ),
            ModuleInput(
                name="max_tokens",
                type="number",
                required=False,
                default=None,
                description="Max tokens override (uses ai_config if not specified)"
            ),
            ModuleInput(
                name="output_schema",
                type="object",
                required=False,
                default=None,
                description="JSON schema for structured output"
            ),
            ModuleInput(
                name="reasoning_effort",
                type="string",
                required=False,
                default=None,
                description="Reasoning effort for reasoning models (low, medium, high)"
            ),
            ModuleInput(
                name="api_key",
                type="string",
                required=False,
                default=None,
                description="API key override (uses environment variable if not specified)"
            ),
            ModuleInput(
                name="metadata",
                type="object",
                required=False,
                default=None,
                description="Optional metadata (e.g., step_id for logging)"
            ),
            ModuleInput(
                name="cache_system_message",
                type="boolean",
                required=False,
                default=None,
                description="Enable prompt caching for system message (OpenAI only)"
            ),
            ModuleInput(
                name="cache_user_prefix",
                type="boolean",
                required=False,
                default=None,
                description="Enable prompt caching for first user message (OpenAI only)"
            )
        ]

    @property
    def outputs(self) -> List[ModuleOutput]:
        return [
            ModuleOutput(
                name="response",
                type="string",
                description="Generated response (string or parsed JSON if schema provided)"
            ),
            ModuleOutput(
                name="response_text",
                type="string",
                description="Raw text response"
            ),
            ModuleOutput(
                name="model",
                type="string",
                description="Model used"
            ),
            ModuleOutput(
                name="usage",
                type="object",
                description="Token usage information"
            )
        ]

    def execute(self, inputs: Dict[str, Any], context) -> Dict[str, Any]:
        """Execute LLM API call via selected provider."""
        try:
            # Import providers to trigger registration
            from . import providers  # noqa

            # Get provider
            provider_id = self.get_input_value(inputs, 'provider') or 'openai'
            provider = ProviderRegistry.get(provider_id)

            # Build configuration from ai_config + explicit inputs
            global_ai_config = context.services.get('ai_config', {})
            module_ai_config = self.get_input_value(inputs, 'ai_config') or {}
            merged_config = {**global_ai_config, **module_ai_config}

            # Get model (explicit input > ai_config > default)
            model = self.get_input_value(inputs, 'model')
            if not model:
                model = merged_config.get('model', 'gpt-4o')

            # Build messages from input
            messages = self._build_messages(inputs, context)

            # Build kwargs from merged config and explicit inputs
            kwargs = {}

            # Temperature
            temp = self.get_input_value(inputs, 'temperature')
            if temp is not None:
                kwargs['temperature'] = temp
            elif 'temperature' in merged_config:
                kwargs['temperature'] = merged_config['temperature']

            # Max tokens
            max_tokens = self.get_input_value(inputs, 'max_tokens')
            if max_tokens is not None:
                kwargs['max_tokens'] = max_tokens
            elif 'max_tokens' in merged_config:
                kwargs['max_tokens'] = merged_config['max_tokens']

            # Reasoning effort
            reasoning_effort = self.get_input_value(inputs, 'reasoning_effort')
            if reasoning_effort is not None:
                kwargs['reasoning_effort'] = reasoning_effort
            elif 'reasoning_effort' in merged_config:
                kwargs['reasoning_effort'] = merged_config['reasoning_effort']

            # Output schema
            output_schema = self.get_input_value(inputs, 'output_schema')
            if output_schema:
                kwargs['output_schema'] = output_schema

            # API key
            api_key = self.get_input_value(inputs, 'api_key')
            if api_key:
                kwargs['api_key'] = api_key

            # Metadata
            metadata = self.get_input_value(inputs, 'metadata')
            if metadata:
                kwargs['metadata'] = metadata

            # Caching options (OpenAI specific, but passed through to provider)
            cache_system = self.get_input_value(inputs, 'cache_system_message')
            if cache_system is not None:
                kwargs['cache_system_message'] = cache_system

            cache_user = self.get_input_value(inputs, 'cache_user_prefix')
            if cache_user is not None:
                kwargs['cache_user_prefix'] = cache_user

            # Make the call
            result = provider.call(model, messages, context, **kwargs)

            # Return standardized output
            return {
                "response": result.get("content"),
                "response_text": result.get("content_text", str(result.get("content", ""))),
                "model": result.get("model", model),
                "usage": result.get("usage", {}),
                "token_usage": result.get("usage", {}).get("total_tokens", 0),
                "token_usage_detailed": {
                    "model_used": model,
                    "prompt_tokens": result.get("usage", {}).get("prompt_tokens", 0),
                    "completion_tokens": result.get("usage", {}).get("completion_tokens", 0),
                    "total_tokens": result.get("usage", {}).get("total_tokens", 0),
                    "cached_tokens": result.get("usage", {}).get("cached_tokens", 0)
                }
            }

        except Exception as e:
            raise ModuleExecutionError(
                self.module_id,
                f"LLM API call failed: {str(e)}",
                e
            )

    def _build_messages(self, inputs: Dict[str, Any], context) -> List[Message]:
        """
        Build Message objects from input data.

        Supports:
        - String input: becomes single user message
        - Array of dicts: each becomes a Message
        - System message: added as first message
        """
        messages = []

        # Add system message first if provided
        system = self.get_input_value(inputs, 'system')
        if system:
            messages.append(Message.text("system", system))

        # Process input
        input_data = self.get_input_value(inputs, 'input')

        if isinstance(input_data, str):
            # Simple string - single user message
            messages.append(Message.text("user", input_data))

        elif isinstance(input_data, list):
            # Array of items
            for item in input_data:
                if isinstance(item, str):
                    # Plain string
                    messages.append(Message.text("user", item))
                elif isinstance(item, dict):
                    # Message dict
                    messages.append(Message.from_dict(item))

        elif isinstance(input_data, dict):
            # Single message dict
            messages.append(Message.from_dict(input_data))

        else:
            # Fallback
            messages.append(Message.text("user", str(input_data)))

        return messages
