"""
User Color Combination Selection Module
Handles user selection from displayed color combinations
"""

import json
from typing import Dict, Any, List, Optional
from engine.module_interface import (
    InteractiveModule, ModuleInput, ModuleOutput, ModuleExecutionError,
    InteractionType, InteractionRequest, InteractionResponse, SelectOption
)


class SelectColorComboModule(InteractiveModule):
    """Get user selection from color combinations (display handled by separate module)"""

    @property
    def module_id(self) -> str:
        return "user.select_color_combo"

    @property
    def inputs(self) -> List[ModuleInput]:
        return [
            ModuleInput(
                name="color_combinations",
                type="object",
                required=True,
                description="Object containing themes array with color options"
            ),
            ModuleInput(
                name="title",
                type="string",
                required=False,
                default="Select Color Combination",
                description="Title to display (not used, kept for compatibility)"
            )
        ]

    @property
    def outputs(self) -> List[ModuleOutput]:
        return [
            ModuleOutput(
                name="selected_combo_number",
                type="integer",
                description="Selected combination number (1-15)"
            ),
            ModuleOutput(
                name="selected_theme_name",
                type="string",
                description="Name of the theme containing selected option"
            ),
            ModuleOutput(
                name="selected_option",
                type="object",
                description="Full details of selected color combination"
            )
        ]

    def _build_combo_list(self, color_combinations: Dict) -> List[Dict]:
        """Build flattened list of all color combinations"""
        themes = color_combinations.get('themes', [])
        all_combos = []
        combo_number = 1

        for theme in themes:
            theme_name = theme.get('theme_name', 'Unnamed Theme')
            options = theme.get('options', [])

            for option in options:
                all_combos.append({
                    'number': combo_number,
                    'theme_name': theme_name,
                    'option': option
                })
                combo_number += 1

        return all_combos

    def get_interaction_request(
        self,
        inputs: Dict[str, Any],
        context
    ) -> Optional[InteractionRequest]:
        """Build the interaction request for color combo selection"""
        color_combinations = inputs['color_combinations']

        # Parse if string
        if isinstance(color_combinations, str):
            color_combinations = json.loads(color_combinations)

        themes = color_combinations.get('themes', [])
        if not themes or len(themes) != 3:
            raise ModuleExecutionError(
                self.module_id,
                f"Expected 3 themes, got {len(themes)}",
                None
            )

        all_combos = self._build_combo_list(color_combinations)

        # Build options with color swatches
        options = []
        for combo in all_combos:
            option = combo['option']

            # Get color values
            text_color = option.get('text_color', '')
            stroke_color = option.get('stroke_color', '')
            shadow_color = option.get('shadow_color', '')
            font_name = option.get('font_name', 'Unknown')

            # Send all raw option data to TUI - let TUI handle formatting
            options.append(SelectOption(
                id=str(combo['number'] - 1),
                label=f"#{combo['number']} - {combo['theme_name']}",
                description="",  # TUI will format from color_combo data
                metadata={
                    'display_type': 'color_combo',  # Explicit display type for TUI
                    'index': combo['number'] - 1,
                    'theme_name': combo['theme_name'],
                    'option': option,
                    'color_combo': option  # Pass the full option data for TUI formatting
                }
            ))

        return InteractionRequest(
            interaction_id=f"color_combo_{id(self)}",
            interaction_type=InteractionType.SELECT_FROM_LIST,
            title="Select Color Combination",
            prompt="Please select a color combination",
            description="Choose a color combination from the available themes",
            options=options,
            min_selections=1,
            max_selections=1,
            allow_custom=False,
            context={
                'combo_count': len(all_combos)
            }
        )

    def execute_with_response(
        self,
        inputs: Dict[str, Any],
        context,
        response: InteractionResponse
    ) -> Dict[str, Any]:
        """Process the user's selection and return results"""
        color_combinations = inputs['color_combinations']

        # Parse if string
        if isinstance(color_combinations, str):
            color_combinations = json.loads(color_combinations)

        all_combos = self._build_combo_list(color_combinations)

        # Get selected index
        selected_idx = None

        if response.selected_options:
            opt = response.selected_options[0]
            if isinstance(opt, dict):
                selected_idx = opt.get('metadata', {}).get('index', 0)
            elif hasattr(opt, 'metadata'):
                selected_idx = opt.metadata.get('index', 0)

        if selected_idx is None and response.selected_indices:
            selected_idx = response.selected_indices[0]

        if selected_idx is None or selected_idx >= len(all_combos):
            raise ModuleExecutionError(
                self.module_id,
                "Invalid color combination selection",
                None
            )

        selected_combo = all_combos[selected_idx]

        context.logger.info(f"Selected: #{selected_idx + 1} from {selected_combo['theme_name']}")

        return {
            "selected_combo_number": selected_idx + 1,
            "selected_theme_name": selected_combo['theme_name'],
            "selected_option": selected_combo['option']
        }
