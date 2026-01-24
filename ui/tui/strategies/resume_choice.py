"""
ResumeChoiceStrategy - Handles workflow resume choice interactions.
"""

from contracts import InteractionRequest, InteractionResponse
from .base import InteractionStrategy


class ResumeChoiceStrategy(InteractionStrategy):
    """Strategy for handling workflow resume choice."""

    def handle(self, request: InteractionRequest) -> InteractionResponse:
        """Handle workflow resume choice."""
        try:
            self._log("")
            self._log("=" * 80)
            self._log(request.title or "SAVED WORKFLOW STATE DETECTED")
            self._log("=" * 80)

            # Display context info
            ctx = request.context
            if ctx.get('completed_step'):
                self._log(f"Last completed step: {ctx['completed_step']}")
            if ctx.get('timestamp'):
                self._log(f"Saved at: {ctx['timestamp']}")
            if ctx.get('next_step'):
                self._log(f"Next step would be: {ctx['next_step']}")

            self._log("")

            while True:
                self._log("Type 'r' to RESUME, 'f' to start FRESH: ")
                user_input = self._prompt("> ").lower().strip()

                if user_input == 'r':
                    return InteractionResponse(
                        interaction_id=request.interaction_id,
                        value="resume"
                    )
                elif user_input == 'f':
                    return InteractionResponse(
                        interaction_id=request.interaction_id,
                        value="fresh"
                    )
                else:
                    self._log_warning("Invalid input. Please type 'r' to resume or 'f' for fresh.")

        except (KeyboardInterrupt, EOFError):
            return InteractionResponse(
                interaction_id=request.interaction_id,
                value="fresh"  # Default to fresh on interrupt
            )
