"""
Step 5: Voice Generation (REFACTORED)

Generates voice direction options and ElevenLabs voice prompts.

REFACTORED to use core modules:
- PromptEngine for prompt construction
- APIExecutor for API calls and schema building
- SelectionHelper for voice selection
- DisplayFormatter for output formatting

Original: workflow_processor.py:2999-3150
"""

from typing import Dict
from .base_step import BaseStep
from core.prompt_engine import PromptEngine
from core.api_executor import APIExecutor
from core.selection_helper import SelectionHelper
from core.display_formatter import DisplayFormatter


class Step5(BaseStep):
    """Step 5: Voice Generation."""

    def __init__(self, *args, **kwargs):
        """Initialize Step5."""
        super().__init__(*args, **kwargs)

        # Initialize core modules
        self.prompt_engine = PromptEngine(
            resolve_reference_fn=self.resolve_reference,
            user_inputs=self.user_inputs
        )
        self.api_executor = APIExecutor(
            ai_provider=self.ai_provider,
            cancel_event=getattr(self, 'cancel_event', None)
        )
        self.selection = SelectionHelper(logger=self.logger)
        self.display = DisplayFormatter(logger=self.logger)

    def execute(self) -> bool:
        """
        Execute Step 5: Generate voice prompts.

        Returns:
            bool: True if step completed successfully
        """
        self.display.print_header("STEP 5: VOICE GENERATION")

        # Execute voice generation
        execution = self.step_config['execution'][0]
        goal = execution.get('goal', '')
        self.logger.info(f"\n{goal}")

        # Build prompt using PromptEngine
        prompt = self.prompt_engine.build_prompt(execution, current_step_id=self.step_id)

        # Build response format using APIExecutor
        response_format = self._get_response_format_schema()

        # Execute API call
        system_message = "You are an AI that helps generate creative content based on user selections. Always respond with valid JSON format."

        content = self.api_executor.execute(
            prompt=prompt,
            system_message=system_message,
            response_format=response_format
        )

        # Store
        self.user_inputs['api_response'] = content
        self.user_inputs['execution'] = [content]

        # Display and handle voice options
        if 'voice_directions' in content:
            self._handle_voice_selection(content['voice_directions'])

        # Save output
        step_output = self.construct_step_output()
        self.save_step_output(step_output, clear_cache=True)

        return True

    # Simplified using APIExecutor.build_nested_schema
    def _get_response_format_schema(self) -> Dict:
        """Get response format schema for voice directions."""
        return self.api_executor.build_nested_schema(
            schema_name="voice_directions_response",
            root_properties={
                "voice_directions": {
                    "type": "array",
                    "items": {
                        "type": "object",
                        "properties": {
                            "direction": {"type": "string"},
                            "elevenlabs_prompt": {"type": "string"}
                        },
                        "required": ["direction", "elevenlabs_prompt"],
                        "additionalProperties": False
                    }
                }
            },
            root_required=["voice_directions"]
        )

    # Refactored using SelectionHelper and DisplayFormatter
    # Copied from workflow_processor.py:2999-3150
    def _handle_voice_selection(self, voice_directions: list) -> None:
        """Display voice directions and let user select."""
        num_voices = self.user_inputs.get('num_voices', 1)

        self.display.print_header("VOICE DIRECTION OPTIONS")

        # Display options using DisplayFormatter
        display_options = []
        for option in voice_directions:
            direction = option.get('direction', '')
            prompt = option.get('elevenlabs_prompt', '')
            preview = prompt[:100] + "..." if len(prompt) > 100 else prompt
            display_options.append(f"{direction}\n   ElevenLabs Prompt: {preview}")

        for idx, display_text in enumerate(display_options, 1):
            self.logger.info(f"\n{idx}. {display_text}")

        # Select voice direction(s) using SelectionHelper
        selected_voices = {}

        for voice_num in range(1, num_voices + 1):
            self.display.print_separator()
            self.logger.info(f"Select voice direction for VOICE {voice_num}:")

            selected_option = self.selection.select_single_from_list(
                items=voice_directions,
                prompt_text="Enter number",
                display_fn=None,  # Already displayed above
                header=None
            )

            if selected_option:
                voice_key = f"voice_{voice_num}"
                selected_voices[voice_key] = selected_option

                direction = selected_option.get('direction', '')
                self.display.print_success(f"Selected for Voice {voice_num}: {direction}")

        # Store selections
        self.user_inputs['selected_voice_directions'] = selected_voices

        # Display summary using DisplayFormatter
        self.display.print_header("VOICE SELECTIONS SUMMARY")
        for voice_key, option in selected_voices.items():
            direction = option.get('direction', '')
            self.logger.info(f"\n{voice_key.upper()}: {direction}")
