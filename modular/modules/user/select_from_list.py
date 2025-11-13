"""
Select From List Module - User selects from a list of options
"""

from typing import Dict, Any, List
from engine.module_interface import Module, ModuleInput, ModuleOutput, ModuleExecutionError


class SelectFromListModule(Module):
    """
    Module for user selection from a list of options.

    Inputs:
        - prompt: Text prompt to display to user
        - options: List of options to choose from
        - default: Default option index (0-based) if user presses Enter (optional)
        - show_index: Whether to show option numbers (default: True)

    Outputs:
        - value: Selected option value
        - index: Index of selected option (0-based)
    """

    @property
    def module_id(self) -> str:
        return "user.select_from_list"

    @property
    def inputs(self) -> List[ModuleInput]:
        return [
            ModuleInput(
                name="prompt",
                type="string",
                required=True,
                description="Prompt text to display to user"
            ),
            ModuleInput(
                name="options",
                type="array",
                required=True,
                description="List of options to choose from"
            ),
            ModuleInput(
                name="default",
                type="number",
                required=False,
                default=None,
                description="Default option index (0-based)"
            ),
            ModuleInput(
                name="show_index",
                type="boolean",
                required=False,
                default=True,
                description="Whether to show option numbers"
            )
        ]

    @property
    def outputs(self) -> List[ModuleOutput]:
        return [
            ModuleOutput(
                name="value",
                type="string",
                description="Selected option value"
            ),
            ModuleOutput(
                name="index",
                type="number",
                description="Index of selected option (0-based)"
            )
        ]

    def execute(self, inputs: Dict[str, Any], context) -> Dict[str, Any]:
        """Execute option selection"""
        try:
            prompt = inputs['prompt']
            options = inputs['options']
            default = self.get_input_value(inputs, 'default')
            show_index = self.get_input_value(inputs, 'show_index')

            # Validate options
            if not options or len(options) == 0:
                raise ModuleExecutionError(
                    self.module_id,
                    "Options list cannot be empty",
                    None
                )

            # Display prompt
            context.logger.info(f"\n{prompt}")

            # Display options
            for i, option in enumerate(options):
                if show_index:
                    context.logger.info(f"  {i + 1}. {option}")
                else:
                    context.logger.info(f"  - {option}")

            # Build input prompt
            if default is not None:
                if 0 <= default < len(options):
                    input_prompt = f"Select option (1-{len(options)}) [{default + 1}]: "
                else:
                    context.logger.warning(f"Invalid default index {default}, ignoring")
                    default = None
                    input_prompt = f"Select option (1-{len(options)}): "
            else:
                input_prompt = f"Select option (1-{len(options)}): "

            # Get selection
            while True:
                try:
                    user_input = input(input_prompt).strip()

                    # Use default if empty
                    if not user_input and default is not None:
                        selected_index = default
                        break

                    # Validate input
                    if not user_input:
                        context.logger.warning("Please select an option.")
                        continue

                    # Parse selection
                    try:
                        selection = int(user_input)
                        if 1 <= selection <= len(options):
                            selected_index = selection - 1
                            break
                        else:
                            context.logger.warning(f"Please enter a number between 1 and {len(options)}.")
                    except ValueError:
                        context.logger.warning(f"Invalid input. Please enter a number between 1 and {len(options)}.")

                except EOFError:
                    raise ModuleExecutionError(
                        self.module_id,
                        "Input stream closed",
                        None
                    )
                except KeyboardInterrupt:
                    raise ModuleExecutionError(
                        self.module_id,
                        "User interrupted selection",
                        None
                    )

            return {
                "value": options[selected_index],
                "index": selected_index
            }

        except ModuleExecutionError:
            raise
        except Exception as e:
            raise ModuleExecutionError(
                self.module_id,
                f"Failed to get user selection: {str(e)}",
                e
            )
