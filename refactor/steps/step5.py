"""
Step 5: Title & Description Generation (REFACTORED)

Generates titles and descriptions for final video publishing.

REFACTORED to use core modules:
- PromptEngine for prompt construction
- APIExecutor for API calls and schema building
- DisplayFormatter for output formatting

Original: workflow_processor.py:3655-3691
"""

from typing import Dict
from .base_step import BaseStep
from core.prompt_engine import PromptEngine
from core.api_executor import APIExecutor
from core.display_formatter import DisplayFormatter


class Step5(BaseStep):
    """Step 5: Title & Description Generation."""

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
        self.display = DisplayFormatter(logger=self.logger)

    def execute(self) -> bool:
        """
        Execute Step 5: Generate titles and descriptions.

        Returns:
            bool: True if step completed successfully
        """
        self.display.print_header("STEP 5: TITLE & DESCRIPTION GENERATION")

        # Execute title/description generation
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

        # Display titles and descriptions
        if 'titles' in content and 'descriptions' in content:
            self._display_captions(content['titles'], content['descriptions'])

        # Save output
        step_output = self.construct_step_output()
        self.save_step_output(step_output, clear_cache=True)

        return True

    def _get_response_format_schema(self) -> Dict:
        """Get response format schema for captions (titles and descriptions)."""
        return self.api_executor.build_nested_schema(
            schema_name="captions_response",
            root_properties={
                "titles": {
                    "type": "array",
                    "description": "10 titles in sentence case, 20-35 characters each",
                    "items": {"type": "string"}
                },
                "descriptions": {
                    "type": "array",
                    "description": "15 descriptions, 240-300 characters each (including '....' and 3 emojis)",
                    "items": {
                        "type": "object",
                        "properties": {
                            "text": {
                                "type": "string",
                                "description": "Description text ending with '....'"
                            },
                            "emojis": {
                                "type": "string",
                                "description": "Exactly 3 emojis, no spaces"
                            }
                        },
                        "required": ["text", "emojis"],
                        "additionalProperties": False
                    }
                }
            },
            root_required=["titles", "descriptions"]
        )

    def _display_captions(self, titles: list, descriptions: list) -> None:
        """
        Display titles and descriptions line by line.

        Copied from workflow_processor.py:3665-3679
        """
        # Display in formatted code block style
        self.logger.info(f"\n{'='*80}")
        self.logger.info("📝 GENERATED CAPTIONS")
        self.logger.info(f"{'='*80}\n")

        # Display titles
        self.logger.info("### Titles (20–35 characters)\n")
        for idx, title in enumerate(titles, 1):
            char_count = len(title)
            self.logger.info(f"{idx}) {title} ({char_count} chars)")

        # Display descriptions
        self.logger.info(f"\n### Descriptions (240–300 characters)\n")
        for idx, desc in enumerate(descriptions, 1):
            text = desc.get('text', '') if isinstance(desc, dict) else desc
            emojis = desc.get('emojis', '') if isinstance(desc, dict) else ''
            full_text = f"{text}{emojis}"
            char_count = len(full_text)
            self.logger.info(f"{idx}) {full_text} ({char_count} chars)")
            self.logger.info("")
