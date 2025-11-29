"""
Confirm Module - Yes/No confirmation prompt
"""

from typing import Dict, Any, List
from engine.module_interface import Module, ModuleInput, ModuleOutput, ModuleExecutionError


class ConfirmModule(Module):
    """
    Module for yes/no confirmation prompts.

    Inputs:
        - prompt: Question to ask user
        - default: Default value if user presses Enter (true/false, optional)

    Outputs:
        - confirmed: Boolean indicating user's response
    """

    @property
    def module_id(self) -> str:
        return "user.confirm"

    @property
    def inputs(self) -> List[ModuleInput]:
        return [
            ModuleInput(
                name="prompt",
                type="string",
                required=True,
                description="Question to ask user"
            ),
            ModuleInput(
                name="default",
                type="boolean",
                required=False,
                default=None,
                description="Default value (true/false)"
            )
        ]

    @property
    def outputs(self) -> List[ModuleOutput]:
        return [
            ModuleOutput(
                name="confirmed",
                type="boolean",
                description="User's response (true for yes, false for no)"
            )
        ]

    def execute(self, inputs: Dict[str, Any], context) -> Dict[str, Any]:
        """Execute confirmation prompt"""
        try:
            prompt = inputs['prompt']
            default = self.get_input_value(inputs, 'default')

            # Build prompt suffix
            if default is True:
                suffix = " [Y/n]: "
            elif default is False:
                suffix = " [y/N]: "
            else:
                suffix = " [y/n]: "

            full_prompt = prompt + suffix

            # Get confirmation
            while True:
                try:
                    # Use router if available, otherwise fall back to input()

                    if hasattr(context, "router") and context.router:

                        user_input = context.router.prompt(full_prompt)

                    else:

                        user_input = input(full_prompt).strip().lower()

                    # Use default if empty
                    if not user_input and default is not None:
                        return {"confirmed": default}

                    # Require input if no default
                    if not user_input and default is None:
                        context.logger.warning("Please answer yes or no.")
                        continue

                    # Parse response
                    if user_input in ['y', 'yes']:
                        return {"confirmed": True}
                    elif user_input in ['n', 'no']:
                        return {"confirmed": False}
                    else:
                        context.logger.warning("Please answer with 'y' or 'n'.")

                except EOFError:
                    raise ModuleExecutionError(
                        self.module_id,
                        "Input stream closed",
                        None
                    )
                except KeyboardInterrupt:
                    raise ModuleExecutionError(
                        self.module_id,
                        "User interrupted confirmation",
                        None
                    )

        except ModuleExecutionError:
            raise
        except Exception as e:
            raise ModuleExecutionError(
                self.module_id,
                f"Failed to get confirmation: {str(e)}",
                e
            )
