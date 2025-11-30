"""
Anthropic API Module - Call Anthropic Claude API
"""

import os
from typing import Dict, Any, List
from engine.module_interface import ExecutableModule, ModuleInput, ModuleOutput, ModuleExecutionError


class AnthropicCallModule(ExecutableModule):
    """
    Module for calling Anthropic Claude API.

    Inputs:
        - prompt: The prompt text
        - model: Claude model to use (default: "claude-3-5-sonnet-20241022")
        - temperature: Temperature 0-1 (default: 0.7)
        - max_tokens: Maximum tokens to generate (default: 4096)
        - api_key: Anthropic API key (optional, uses ANTHROPIC_API_KEY env var if not provided)

    Outputs:
        - response: Generated text response
        - model: Model used
        - usage: Token usage information
    """

    @property
    def module_id(self) -> str:
        return "api.anthropic"

    @property
    def inputs(self) -> List[ModuleInput]:
        return [
            ModuleInput(
                name="prompt",
                type="string",
                required=False,
                default=None,
                description="The prompt text (use this OR messages, not both)"
            ),
            ModuleInput(
                name="messages",
                type="array",
                required=False,
                default=None,
                description="Conversation messages array (use this OR prompt, not both)"
            ),
            ModuleInput(
                name="system",
                type="string",
                required=False,
                default=None,
                description="System message (optional)"
            ),
            ModuleInput(
                name="model",
                type="string",
                required=False,
                default="claude-3-5-sonnet-20241022",
                description="Claude model to use"
            ),
            ModuleInput(
                name="temperature",
                type="number",
                required=False,
                default=0.7,
                description="Temperature 0-1"
            ),
            ModuleInput(
                name="max_tokens",
                type="number",
                required=False,
                default=4096,
                description="Maximum tokens to generate"
            ),
            ModuleInput(
                name="api_key",
                type="string",
                required=False,
                default=None,
                description="Anthropic API key (uses ANTHROPIC_API_KEY env var if not provided)"
            )
        ]

    @property
    def outputs(self) -> List[ModuleOutput]:
        return [
            ModuleOutput(
                name="response",
                type="string",
                description="Generated text response"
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
        """Execute Anthropic API call"""
        try:
            from anthropic import Anthropic
        except ImportError:
            raise ModuleExecutionError(
                self.module_id,
                "anthropic library not installed. Install with: pip install anthropic",
                None
            )

        try:
            prompt = self.get_input_value(inputs, 'prompt')
            messages = self.get_input_value(inputs, 'messages')
            system = self.get_input_value(inputs, 'system')
            model = self.get_input_value(inputs, 'model')
            temperature = self.get_input_value(inputs, 'temperature')
            max_tokens = int(self.get_input_value(inputs, 'max_tokens'))
            api_key = self.get_input_value(inputs, 'api_key')

            # Validate inputs
            if not prompt and not messages:
                raise ModuleExecutionError(
                    self.module_id,
                    "Either 'prompt' or 'messages' must be provided",
                    None
                )

            if prompt and messages:
                raise ModuleExecutionError(
                    self.module_id,
                    "Cannot provide both 'prompt' and 'messages' - use one or the other",
                    None
                )

            # Get API key from env if not provided
            if not api_key:
                api_key = os.getenv('ANTHROPIC_API_KEY')
                if not api_key:
                    raise ModuleExecutionError(
                        self.module_id,
                        "Anthropic API key not provided and ANTHROPIC_API_KEY env var not set",
                        None
                    )

            # Initialize client
            client = Anthropic(api_key=api_key)

            # Build messages array
            # Note: Anthropic doesn't include system message in messages array - it's a separate parameter
            if messages:
                # Use provided messages array (should only contain user/assistant roles)
                api_messages = messages.copy() if isinstance(messages, list) else [messages]
            else:
                # Build from prompt
                api_messages = [{"role": "user", "content": prompt}]

            context.logger.debug(f"Calling Anthropic API with model: {model}")

            # Build API call parameters
            api_params = {
                "model": model,
                "max_tokens": max_tokens,
                "temperature": temperature,
                "messages": api_messages
            }

            # Add system message if provided (as separate parameter for Anthropic)
            if system:
                api_params["system"] = system

            # Make API call
            response = client.messages.create(**api_params)

            # Extract response text
            response_text = response.content[0].text

            # Get usage info
            usage = {
                "input_tokens": response.usage.input_tokens,
                "output_tokens": response.usage.output_tokens,
                "total_tokens": response.usage.input_tokens + response.usage.output_tokens
            }

            import json
            usage_str = json.dumps(usage)
            context.logger.info(
                f"Anthropic API call completed - Token usage: {usage_str}"
            )

            return {
                "response": response_text,
                "model": response.model,
                "usage": usage
            }

        except Exception as e:
            raise ModuleExecutionError(
                self.module_id,
                f"Anthropic API call failed: {str(e)}",
                e
            )
