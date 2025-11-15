"""
Text Input Module - Get text input from user
"""

from typing import Dict, Any, List
from engine.module_interface import Module, ModuleInput, ModuleOutput, ModuleExecutionError


class TextInputModule(Module):
    """
    Module for getting text input from user via terminal.

    Inputs:
        - prompt: Text prompt to display to user
        - default: Default value if user presses Enter (optional)
        - allow_empty: Whether to allow empty input (default: False)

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
            ),
            ModuleInput(
                name="allow_empty",
                type="boolean",
                required=False,
                default=False,
                description="Whether to allow empty input"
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
            allow_empty = self.get_input_value(inputs, 'allow_empty')

            while True:
                # Display prompt with default if provided
                if default:
                    full_prompt = f"{prompt} [{default}]: "
                else:
                    full_prompt = f"{prompt}: "

                # Get input
                # Use router if available, otherwise fall back to input()

                if hasattr(context, "router") and context.router:

                    user_input = context.router.prompt(full_prompt)

                else:

                    user_input = input(full_prompt).strip()

                # Use default if empty and default provided
                if not user_input and default:
                    user_input = default
                    break

                # Check if empty input is allowed
                if not user_input and not allow_empty and not default:
                    context.logger.warning("Input cannot be empty. Please try again.")
                    continue

                break

            return {"value": user_input}

        except KeyboardInterrupt:
            raise ModuleExecutionError(
                self.module_id,
                "User interrupted input",
                None
            )
        except EOFError:
            raise ModuleExecutionError(
                self.module_id,
                "Input stream closed",
                None
            )
        except Exception as e:
            raise ModuleExecutionError(
                self.module_id,
                f"Failed to get user input: {str(e)}",
                e
            )
