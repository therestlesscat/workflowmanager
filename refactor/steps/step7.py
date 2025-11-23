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
import re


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

    def _hex_to_ansi_swatch(self, hex_color: str) -> str:
        """Convert HEX color to ANSI colored block for terminal display.

        Copied from workflow_processor.py:671-698
        """
        try:
            # Remove # if present
            hex_color = hex_color.lstrip('#')

            # Parse RGB values
            r = int(hex_color[0:2], 16)
            g = int(hex_color[2:4], 16)
            b = int(hex_color[4:6], 16)

            # Create ANSI 24-bit color escape sequence (background color)
            ansi_color = f"\033[48;2;{r};{g};{b}m"
            reset = "\033[0m"

            # Return colored block (two spaces for better visibility)
            return f"{ansi_color}  {reset}"
        except Exception:
            # If conversion fails, return empty string
            return "  "

    def _strip_ansi_codes(self, text: str) -> str:
        """Remove ANSI escape codes from a string.

        Copied from workflow_processor.py:700-711
        """
        ansi_escape = re.compile(r'\x1B(?:[@-Z\\-_]|\[[0-?]*[ -/]*[@-~])')
        return ansi_escape.sub('', text)

    def _pad_with_ansi(self, text: str, width: int) -> str:
        """Pad a string to a specific width, accounting for ANSI codes.

        Copied from workflow_processor.py:713-727
        """
        visual_length = len(self._strip_ansi_codes(text))
        padding_needed = width - visual_length
        if padding_needed > 0:
            return text + (' ' * padding_needed)
        return text

    def _handle_color_selection(self, themes: list) -> None:
        """Display color themes table with swatches and allow user selection.

        Copied from workflow_processor.py:729-827
        """
        placement = self.user_inputs.get('placement', 'unknown')

        self.logger.info(f"\n{'='*80}")
        self.logger.info(f"🎨 TEXT OVERLAY COLOR COMBINATIONS — {placement.upper()} REGION")
        self.logger.info(f"{'='*80}\n")

        # Display all themes and options in a table format
        combo_number = 1
        all_combos = []  # Store all combos for selection

        for theme in themes:
            theme_name = theme.get('theme_name', 'Unnamed Theme')
            options = theme.get('options', [])

            self.logger.info(f"### {theme_name}\n")
            self.logger.info(f"{'─'*128}")
            self.logger.info(f"{'#':<5} {'Font':<35} {'Text':<20} {'Stroke':<20} {'Shadow':<20} {'Shadow Details':<28}")
            self.logger.info(f"{'─'*128}")

            for option in options:
                font = option.get('font_name', 'N/A')
                text_color = option.get('text_color', '#000000')
                stroke_color = option.get('stroke_color', '#000000')
                shadow_color = option.get('shadow_color', '#000000')
                shadow_opacity = option.get('shadow_opacity', 50)
                shadow_angle = option.get('shadow_angle', 135)
                shadow_distance = option.get('shadow_distance', 3)
                shadow_size = option.get('shadow_size', 1)
                shadow_blur = option.get('shadow_blur', 6)

                # Create color swatches
                text_swatch = self._hex_to_ansi_swatch(text_color)
                stroke_swatch = self._hex_to_ansi_swatch(stroke_color)
                shadow_swatch = self._hex_to_ansi_swatch(shadow_color)

                # Format color display with swatches
                text_display = f"{text_swatch} {text_color}"
                stroke_display = f"{stroke_swatch} {stroke_color}"
                shadow_display = f"{shadow_swatch} {shadow_color}"

                # Format shadow details
                shadow_details = f"{int(shadow_opacity)}% ∠{int(shadow_angle)}° {int(shadow_distance)}px {int(shadow_size)}px {int(shadow_blur)}px"

                # Pad each field accounting for ANSI codes
                combo_str = f"{combo_number:<5}"
                font_str = self._pad_with_ansi(font, 35)
                text_str = self._pad_with_ansi(text_display, 20)
                stroke_str = self._pad_with_ansi(stroke_display, 20)
                shadow_str = self._pad_with_ansi(shadow_display, 20)
                details_str = self._pad_with_ansi(shadow_details, 28)

                # Display row with proper alignment
                self.logger.info(f"{combo_str}{font_str}{text_str}{stroke_str}{shadow_str}{details_str}")

                # Store combo for selection
                all_combos.append({
                    'number': combo_number,
                    'theme_name': theme_name,
                    'option': option
                })
                combo_number += 1

            self.logger.info("")  # Blank line between themes

        # Ask user to select
        self.logger.info(f"{'='*80}")
        selected_idx = None
        while selected_idx is None:
            try:
                selection = input(f"\nPlease select a color combination (1-{len(all_combos)}): ").strip()
                idx = int(selection)
                if 1 <= idx <= len(all_combos):
                    selected_idx = idx
                    selected_combo = all_combos[idx - 1]

                    self.logger.info(f"\n✓ Selected: #{idx} from {selected_combo['theme_name']}")

                    # Store selection in user_inputs
                    self.user_inputs['selected_combo_number'] = idx
                    self.user_inputs['selected_theme_name'] = selected_combo['theme_name']
                    self.user_inputs['selected_option'] = selected_combo['option']

                else:
                    self.logger.warning(f"Please enter a number between 1 and {len(all_combos)}")
            except ValueError:
                self.logger.warning("Please enter a valid number")
