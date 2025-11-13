"""
OpenAI API Module - Call OpenAI API for completions
"""

import os
from typing import Dict, Any, List
from engine.module_interface import Module, ModuleInput, ModuleOutput, ModuleExecutionError


class OpenAICallModule(Module):
    """
    Module for calling OpenAI API.

    Inputs:
        - prompt: The prompt text
        - model: OpenAI model to use (default: "gpt-4")
        - temperature: Temperature 0-2 (default: 0.7)
        - max_tokens: Maximum tokens to generate (optional)
        - api_key: OpenAI API key (optional, uses OPENAI_API_KEY env var if not provided)

    Outputs:
        - response: Generated text response
        - model: Model used
        - usage: Token usage information
    """

    @property
    def module_id(self) -> str:
        return "api.openai"

    @property
    def inputs(self) -> List[ModuleInput]:
        return [
            ModuleInput(
                name="prompt",
                type="string",
                required=True,
                description="The prompt text"
            ),
            ModuleInput(
                name="model",
                type="string",
                required=False,
                default="gpt-4",
                description="OpenAI model to use"
            ),
            ModuleInput(
                name="temperature",
                type="number",
                required=False,
                default=0.7,
                description="Temperature 0-2"
            ),
            ModuleInput(
                name="max_tokens",
                type="number",
                required=False,
                default=None,
                description="Maximum tokens to generate"
            ),
            ModuleInput(
                name="api_key",
                type="string",
                required=False,
                default=None,
                description="OpenAI API key (uses OPENAI_API_KEY env var if not provided)"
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
        """Execute OpenAI API call"""
        try:
            from openai import OpenAI
        except ImportError:
            raise ModuleExecutionError(
                self.module_id,
                "openai library not installed. Install with: pip install openai",
                None
            )

        try:
            prompt = inputs['prompt']
            model = self.get_input_value(inputs, 'model')
            temperature = self.get_input_value(inputs, 'temperature')
            max_tokens = self.get_input_value(inputs, 'max_tokens')
            api_key = self.get_input_value(inputs, 'api_key')

            # Get API key from env if not provided
            if not api_key:
                api_key = os.getenv('OPENAI_API_KEY')
                if not api_key:
                    raise ModuleExecutionError(
                        self.module_id,
                        "OpenAI API key not provided and OPENAI_API_KEY env var not set",
                        None
                    )

            # Initialize client
            client = OpenAI(api_key=api_key)

            context.logger.debug(f"Calling OpenAI API with model: {model}")

            # Prepare completion params
            completion_params = {
                "model": model,
                "messages": [{"role": "user", "content": prompt}],
                "temperature": temperature
            }

            if max_tokens is not None:
                completion_params["max_tokens"] = int(max_tokens)

            # Make API call
            response = client.chat.completions.create(**completion_params)

            # Extract response text
            response_text = response.choices[0].message.content

            # Get usage info
            usage = {
                "prompt_tokens": response.usage.prompt_tokens,
                "completion_tokens": response.usage.completion_tokens,
                "total_tokens": response.usage.total_tokens
            }

            context.logger.info(
                f"✓ OpenAI API call completed: {usage['total_tokens']} tokens"
            )

            return {
                "response": response_text,
                "model": response.model,
                "usage": usage
            }

        except Exception as e:
            raise ModuleExecutionError(
                self.module_id,
                f"OpenAI API call failed: {str(e)}",
                e
            )
