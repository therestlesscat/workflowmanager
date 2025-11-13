"""
Step 7: Text Overlay Color Generation (REFACTORED)

Analyzes image regions and generates color combinations for text overlays.

REFACTORED to use core modules:
- PromptEngine for prompt construction
- APIExecutor for API calls and schema building
- SelectionHelper for placement and color selection
- DisplayFormatter for output formatting

Original: workflow_processor.py:3151-3370
"""

from typing import Dict, Optional
import os
from .base_step import BaseStep
from core.prompt_engine import PromptEngine
from core.api_executor import APIExecutor
from core.selection_helper import SelectionHelper
from core.display_formatter import DisplayFormatter
from utils.json_utils import encode_image_to_base64


class Step7(BaseStep):
    """Step 7: Text Overlay Color Generation."""

    def __init__(self, *args, **kwargs):
        """Initialize Step7."""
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
        Execute Step 7: Generate text overlay color combinations.

        Returns:
            bool: True if step completed successfully
        """
        self.display.print_header("STEP 7: TEXT OVERLAY COLOR GENERATION")

        # Ask for placement selection first
        self._get_placement_selection()

        # Execute color generation with image analysis
        execution = self.step_config['execution'][0]
        goal = execution.get('goal', '')
        self.logger.info(f"\n{goal}")

        # Build prompt using PromptEngine
        prompt = self.prompt_engine.build_prompt(execution, current_step_id=self.step_id)

        # Get image path and encode
        prompt_structure = execution.get('prompt_structure', {})
        image_input_key = prompt_structure.get('image_input')

        include_image = None
        if image_input_key:
            image_path = self._resolve_image_path(image_input_key, execution)
            base64_str, image_format = encode_image_to_base64(image_path)
            include_image = (base64_str, image_format)

        # Build response format schema
        response_format = self._build_response_format_schema()

        # Execute API call using APIExecutor
        system_message = "You are an AI that analyzes images and generates color combinations for text overlays. Always respond with valid JSON format."

        content = self.api_executor.execute(
            prompt=prompt,
            system_message=system_message,
            response_format=response_format,
            include_image=include_image
        )

        # Store in user_inputs
        self.user_inputs['api_response'] = content
        self.user_inputs['execution'] = [content]

        # Display and handle color combination selection
        if 'themes' in content:
            self._handle_color_selection(content['themes'])

        # Save output
        step_output = self.construct_step_output()
        self.save_step_output(step_output, clear_cache=True)

        return True

    def _get_placement_selection(self) -> None:
        """Ask user for text placement preference."""
        self.display.print_section("TEXT PLACEMENT SELECTION")

        placements = ['top', 'middle', 'bottom']

        self.logger.info("Select text overlay placement region:")
        for i, placement in enumerate(placements, 1):
            self.logger.info(f"{i}. {placement.capitalize()}")

        while True:
            try:
                choice = input("\nEnter selection (1-3): ").strip()
                idx = int(choice) - 1
                if 0 <= idx < len(placements):
                    selected = placements[idx]
                    self.user_inputs['placement'] = selected
                    self.logger.info(f"✓ Selected: {selected}\n")
                    break
                else:
                    self.logger.warning("Invalid selection. Please choose 1-3.")
            except (ValueError, KeyboardInterrupt):
                self.logger.warning("Invalid input. Please enter a number 1-3.")

    def _resolve_image_path(self, image_input_key: str, execution: Dict) -> str:
        """Resolve image path from template variable."""
        image_path_template = image_input_key.strip('{}')

        # Check dynamic_input mapping
        dynamic_input = execution.get('dynamic_input', {})
        if image_path_template in dynamic_input:
            mapped_value = dynamic_input[image_path_template]
            if isinstance(mapped_value, dict) and '$ref' in mapped_value:
                image_path = self.resolve_reference(mapped_value, current_step_id=self.step_id)
            elif isinstance(mapped_value, str):
                mapped_key = mapped_value.strip('{}')
                image_path = self.user_inputs.get(mapped_key)
            else:
                image_path = self.user_inputs.get(image_path_template)
        else:
            image_path = self.user_inputs.get(image_path_template)

        if not image_path:
            raise ValueError(f"Image path not found for key: {image_path_template}")

        return image_path

    def _build_response_format_schema(self) -> Dict:
        """Build response format schema for color themes."""
        return self.api_executor.build_nested_schema(
            schema_name="text_color_themes_response",
            root_properties={
                "themes": {
                    "type": "array",
                    "items": {
                        "type": "object",
                        "properties": {
                            "theme_name": {"type": "string"},
                            "options": {
                                "type": "array",
                                "items": {
                                    "type": "object",
                                    "properties": {
                                        "font_name": {"type": "string"},
                                        "text_color": {"type": "string"},
                                        "stroke_color": {"type": "string"},
                                        "shadow_color": {"type": "string"},
                                        "shadow_opacity": {"type": "number"},
                                        "shadow_angle": {"type": "number"},
                                        "shadow_distance": {"type": "number"},
                                        "shadow_size": {"type": "number"},
                                        "shadow_blur": {"type": "number"}
                                    },
                                    "required": [
                                        "font_name", "text_color", "stroke_color", "shadow_color",
                                        "shadow_opacity", "shadow_angle", "shadow_distance",
                                        "shadow_size", "shadow_blur"
                                    ],
                                    "additionalProperties": False
                                },
                                "minItems": 5,
                                "maxItems": 5
                            }
                        },
                        "required": ["theme_name", "options"],
                        "additionalProperties": False
                    },
                    "minItems": 3,
                    "maxItems": 3
                }
            },
            root_required=["themes"]
        )

    def _handle_color_selection(self, themes: list) -> None:
        """Display color themes and let user select a combination."""
        self.display.print_header("COLOR COMBINATION OPTIONS")

        # Flatten all options with theme context
        all_options = []
        combo_number = 1

        for theme in themes:
            theme_name = theme.get('theme_name', 'Unknown Theme')
            options = theme.get('options', [])

            self.display.print_section(f"THEME: {theme_name}")

            for option in options:
                # Display this option
                self.logger.info(f"\n[{combo_number}] {option.get('font_name', 'Unknown Font')}")
                self.logger.info(f"  Text: {option.get('text_color', 'N/A')}")
                self.logger.info(f"  Stroke: {option.get('stroke_color', 'N/A')}")
                self.logger.info(f"  Shadow: {option.get('shadow_color', 'N/A')} "
                               f"(opacity: {option.get('shadow_opacity', 0)}, "
                               f"angle: {option.get('shadow_angle', 0)}°, "
                               f"distance: {option.get('shadow_distance', 0)}px, "
                               f"blur: {option.get('shadow_blur', 0)}px)")

                # Store with metadata
                option_with_theme = option.copy()
                option_with_theme['theme_name'] = theme_name
                option_with_theme['combo_number'] = combo_number
                all_options.append(option_with_theme)

                combo_number += 1

        # Get user selection
        self.logger.info(f"\n{'='*80}")
        while True:
            try:
                choice = input(f"Select color combination (1-{len(all_options)}): ").strip()
                selected_num = int(choice)
                if 1 <= selected_num <= len(all_options):
                    break
                else:
                    self.logger.warning(f"Please enter a number between 1 and {len(all_options)}.")
            except (ValueError, KeyboardInterrupt):
                self.logger.warning("Invalid input. Please enter a number.")

        # Store selection
        selected_option = all_options[selected_num - 1]
        self.user_inputs['selected_combo_number'] = selected_num
        self.user_inputs['selected_theme_name'] = selected_option['theme_name']

        # Store full option details (remove metadata keys)
        option_details = {k: v for k, v in selected_option.items()
                         if k not in ['theme_name', 'combo_number']}
        self.user_inputs['selected_option'] = option_details

        self.logger.info(f"\n✓ Selected combination #{selected_num} from theme '{selected_option['theme_name']}'")
        self.logger.info(f"  Font: {option_details['font_name']}")
        self.logger.info(f"  Text: {option_details['text_color']}")
        self.logger.info(f"  Stroke: {option_details['stroke_color']}")
        self.logger.info(f"  Shadow: {option_details['shadow_color']}\n")
