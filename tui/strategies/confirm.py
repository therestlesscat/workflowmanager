"""
ConfirmStrategy - Handles confirmation (yes/no) interactions.
"""

from contracts import InteractionRequest, InteractionResponse
from .base import InteractionStrategy


class ConfirmStrategy(InteractionStrategy):
    """Strategy for handling confirmation interactions."""

    def handle(self, request: InteractionRequest) -> InteractionResponse:
        """Handle confirmation interaction."""
        try:
            # Build prompt suffix
            if request.default_confirm is True:
                suffix = " [Y/n]: "
            elif request.default_confirm is False:
                suffix = " [y/N]: "
            else:
                suffix = " [y/n]: "

            full_prompt = request.prompt + suffix

            while True:
                user_input = self._prompt(full_prompt).lower()

                # Use default if empty
                if not user_input and request.default_confirm is not None:
                    return InteractionResponse(
                        interaction_id=request.interaction_id,
                        value=request.default_confirm
                    )

                if not user_input:
                    self._log_warning("Please answer yes or no.")
                    continue

                if user_input in ['y', 'yes']:
                    return InteractionResponse(
                        interaction_id=request.interaction_id,
                        value=True
                    )
                elif user_input in ['n', 'no']:
                    return InteractionResponse(
                        interaction_id=request.interaction_id,
                        value=False
                    )
                else:
                    self._log_warning("Please answer with 'y' or 'n'.")

        except (KeyboardInterrupt, EOFError):
            return InteractionResponse(
                interaction_id=request.interaction_id,
                cancelled=True
            )
