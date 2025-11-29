"""
Confirm Module - Yes/No confirmation prompt
"""

from typing import Dict, Any, List, Optional
from engine.module_interface import (
    Module, ModuleInput, ModuleOutput, ModuleExecutionError,
    InteractionType, InteractionRequest, InteractionResponse
)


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

    def requires_interaction(self) -> bool:
        """This module always requires user interaction"""
        return True

    def get_interaction_request(
        self,
        inputs: Dict[str, Any],
        context
    ) -> Optional[InteractionRequest]:
        """Build the interaction request for confirmation"""
        prompt = inputs['prompt']
        default = self.get_input_value(inputs, 'default')

        return InteractionRequest(
            interaction_type=InteractionType.CONFIRM,
            interaction_id=f"confirm_{id(self)}",
            prompt=prompt,
            default_confirm=default,
            yes_label="Yes",
            no_label="No",
            context={
                "module_id": self.module_id
            }
        )

    def execute_with_response(
        self,
        inputs: Dict[str, Any],
        context,
        response: InteractionResponse
    ) -> Dict[str, Any]:
        """Execute with the user's confirmation response"""
        if response.cancelled:
            raise ModuleExecutionError(
                self.module_id,
                "User cancelled confirmation",
                None
            )

        # response.value should be True/False for confirm
        return {"confirmed": bool(response.value)}

    def execute(self, inputs: Dict[str, Any], context) -> Dict[str, Any]:
        """
        Execute confirmation prompt (legacy interactive mode).

        This method is kept for backward compatibility with CLI mode.
        The workflow manager will call get_interaction_request() and
        execute_with_response() for API mode.
        """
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
