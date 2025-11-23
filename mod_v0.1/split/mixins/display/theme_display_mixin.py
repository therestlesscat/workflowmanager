"""
Color theme display and selection

Mixin for WorkflowProcessor class.
Contains methods: _display_and_select_color_themes
NO LOGIC CHANGES - exact copy of original code
"""

from typing import Dict, List, Optional, Any

class ThemeDisplayMixin:
    """Mixin class containing color theme display and selection."""

    def _display_and_select_color_themes(self, content: Dict, allow_selection: bool = True) -> None:
        """Display color themes table with swatches and optionally allow user selection.

        Args:
            content: Dictionary containing 'themes' array
            allow_selection: If True, prompt user to select a combination
        """
        themes = content.get('themes', [])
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

        if not allow_selection:
            # Just display, no selection needed
            return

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


