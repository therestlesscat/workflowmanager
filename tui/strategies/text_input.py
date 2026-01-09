"""
TextInputStrategy - Handles text input interactions.
"""

from contracts import InteractionRequest, InteractionResponse
from .base import InteractionStrategy


class TextInputStrategy(InteractionStrategy):
    """Strategy for handling text input interactions."""

    def handle(self, request: InteractionRequest) -> InteractionResponse:
        """Handle text input interaction."""
        try:
            # Build prompt from title
            title = request.title or "Input"
            if request.default_value:
                full_prompt = f"{title} [{request.default_value}]: "
            else:
                full_prompt = f"{title}: "

            while True:
                if request.multiline:
                    user_input = self._prompt_multiline(full_prompt)
                else:
                    user_input = self._prompt(full_prompt)

                # Check for extra options (like retry triggers)
                if request.extra_options:
                    for opt in request.extra_options:
                        if user_input.lower() == opt.id.lower():
                            return InteractionResponse(
                                interaction_id=request.interaction_id,
                                jump_back_requested=True,
                                jump_back_target=opt.id
                            )

                # Use default if empty
                if not user_input and request.default_value:
                    user_input = request.default_value
                    break

                # Validate non-empty if required
                if not user_input and not request.allow_empty:
                    self._log_warning("Input cannot be empty. Please try again.")
                    continue

                break

            return InteractionResponse(
                interaction_id=request.interaction_id,
                value=user_input
            )

        except (KeyboardInterrupt, EOFError):
            return InteractionResponse(
                interaction_id=request.interaction_id,
                cancelled=True
            )
