"""
Character Limiter Module - Limit text to maximum character count
"""

from typing import Dict, Any, List
from engine.module_interface import ExecutableModule, ModuleInput, ModuleOutput, ModuleExecutionError


class CharacterLimiterModule(ExecutableModule):
    """
    Module for limiting text to a maximum number of characters.

    Inputs:
        - text: Text to limit
        - max_chars: Maximum number of characters
        - suffix: Optional suffix to add when truncated (default: "...")

    Outputs:
        - limited_text: Text limited to max_chars
        - was_truncated: Boolean indicating if text was truncated
        - original_length: Original character count
    """

    @property
    def module_id(self) -> str:
        return "prompt.character_limiter"

    @property
    def inputs(self) -> List[ModuleInput]:
        return [
            ModuleInput(
                name="text",
                type="string",
                required=True,
                description="Text to limit"
            ),
            ModuleInput(
                name="max_chars",
                type="number",
                required=True,
                description="Maximum number of characters"
            ),
            ModuleInput(
                name="suffix",
                type="string",
                required=False,
                default="...",
                description="Suffix to add when truncated"
            )
        ]

    @property
    def outputs(self) -> List[ModuleOutput]:
        return [
            ModuleOutput(
                name="limited_text",
                type="string",
                description="Text limited to max_chars"
            ),
            ModuleOutput(
                name="was_truncated",
                type="boolean",
                description="Whether text was truncated"
            ),
            ModuleOutput(
                name="original_length",
                type="number",
                description="Original character count"
            )
        ]

    def execute(self, inputs: Dict[str, Any], context) -> Dict[str, Any]:
        """Execute character limiting"""
        try:
            text = inputs['text']
            max_chars = int(inputs['max_chars'])
            suffix = self.get_input_value(inputs, 'suffix')

            original_length = len(text)

            # Check if truncation needed
            if len(text) <= max_chars:
                return {
                    "limited_text": text,
                    "was_truncated": False,
                    "original_length": original_length
                }

            # Truncate and add suffix
            available_chars = max_chars - len(suffix)
            if available_chars < 0:
                available_chars = max_chars

            limited_text = text[:available_chars] + suffix

            context.logger.debug(
                f"✓ Limited text from {original_length} to {len(limited_text)} chars"
            )

            return {
                "limited_text": limited_text,
                "was_truncated": True,
                "original_length": original_length
            }

        except Exception as e:
            raise ModuleExecutionError(
                self.module_id,
                f"Failed to limit characters: {str(e)}",
                e
            )
