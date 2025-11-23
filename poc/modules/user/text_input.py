"""
User Text Input Module - Get text input from user
"""

from typing import Dict, Any, List
from poc.engine.module_interface import Module, ModuleInput, ModuleOutput, ModuleExecutionError


class TextInputModule(Module):
    """
    Module for getting text input from user via terminal.

    Inputs:
        - prompt: Text prompt to display to user

    Outputs:
        - value: User's input as string
    """

    @property
    def module_id(self) -> str:
        return "user.text_input"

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
                name="default",
                type="string",
                required=False,
                default="",
                description="Default value if user presses Enter"
            )
        ]

    @property
    def outputs(self) -> List[ModuleOutput]:
        return [
            ModuleOutput(
                name="value",
                type="string",
                description="User's input text"
            )
        ]

    def execute(self, inputs: Dict[str, Any], context) -> Dict[str, Any]:
        """Execute text input"""
        try:
            prompt = inputs['prompt']
            default = self.get_input_value(inputs, 'default')

            # Display prompt
            if default:
                full_prompt = f"{prompt} [{default}]: "
            else:
                full_prompt = f"{prompt}: "

            # Get input
            user_input = input(full_prompt).strip()

            # Use default if empty and default provided
            if not user_input and default:
                user_input = default

            return {"value": user_input}

        except KeyboardInterrupt:
            raise ModuleExecutionError(
                self.module_id,
                "User interrupted input",
                None
            )
        except Exception as e:
            raise ModuleExecutionError(
                self.module_id,
                f"Failed to get user input: {str(e)}",
                e
            )
