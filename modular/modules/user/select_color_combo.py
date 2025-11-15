"""
User Color Combination Selection Module
Handles user selection from displayed color combinations (display is handled separately)
"""

from typing import Dict, Any, List
from engine.module_interface import Module, ModuleInput, ModuleOutput, ModuleExecutionError


class SelectColorComboModule(Module):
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

    def execute(self, inputs: Dict[str, Any], context) -> Dict[str, Any]:
        """Get user selection (display is handled by separate print_templated module)"""
        try:
            import json

            color_combinations = inputs['color_combinations']

            # Parse if string
            if isinstance(color_combinations, str):
                color_combinations = json.loads(color_combinations)

            # Extract themes
            themes = color_combinations.get('themes', [])
            if not themes or len(themes) != 3:
                raise ModuleExecutionError(
                    self.module_id,
                    f"Expected 3 themes, got {len(themes)}",
                    None
                )

            # Build combo map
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

            # Get user selection
            context.logger.info(f"{'='*80}")
            selected_idx = None
            while selected_idx is None:
                try:
                    selection = input(f"\nPlease select a color combination (1-{len(all_combos)}): ").strip()
                    idx = int(selection)
                    if 1 <= idx <= len(all_combos):
                        selected_idx = idx
                        selected_combo = all_combos[idx - 1]

                        context.logger.info(f"\nSelected: #{idx} from {selected_combo['theme_name']}")

                        return {
                            "selected_combo_number": idx,
                            "selected_theme_name": selected_combo['theme_name'],
                            "selected_option": selected_combo['option']
                        }
                    else:
                        context.logger.warning(f"Please enter a number between 1 and {len(all_combos)}")
                except ValueError:
                    context.logger.warning("Please enter a valid number")
                except KeyboardInterrupt:
                    raise ModuleExecutionError(
                        self.module_id,
                        "Selection cancelled by user",
                        None
                    )

        except ModuleExecutionError:
            raise
        except Exception as e:
            raise ModuleExecutionError(
                self.module_id,
                f"Failed to get color combination selection: {str(e)}",
                e
            )
