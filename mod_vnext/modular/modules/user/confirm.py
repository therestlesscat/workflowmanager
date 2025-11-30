"""
Confirm Module - Yes/No confirmation prompt
"""

from typing import Dict, Any, List, Optional
from engine.module_interface import (
    InteractiveModule, ModuleInput, ModuleOutput, ModuleExecutionError,
    InteractionType, InteractionRequest, InteractionResponse
)


class ConfirmModule(InteractiveModule):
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
