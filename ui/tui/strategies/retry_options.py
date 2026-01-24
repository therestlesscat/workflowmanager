"""
RetryOptionsStrategy - Handles retry parameter modification interactions.
"""

from contracts import InteractionRequest, InteractionResponse
from .base import InteractionStrategy


class RetryOptionsStrategy(InteractionStrategy):
    """Strategy for handling retry parameter modification."""

    def handle(self, request: InteractionRequest) -> InteractionResponse:
        """Handle retry parameter modification."""
        try:
            self._log("")
            self._log("=" * 80)
            self._log(request.title or "Retry Options")
            self._log("=" * 80)

            # Display modifiable parameters
            params = request.options
            self._log("")
            self._log("Modify parameters for regeneration:")
            self._log("")

            for i, param in enumerate(params, 1):
                if param.description:
                    self._log(f"  {i}. {param.label} - {param.description}")
                else:
                    self._log(f"  {i}. {param.label}")

            # Show feedback option if available
            feedback_enabled = request.context.get('feedback_enabled', False)
            feedback_num = None
            if feedback_enabled:
                feedback_num = len(params) + 1
                self._log(f"  {feedback_num}. feedback - Add feedback/guidance")

            self._log("")
            self._log("Press Enter to continue, or select option to modify:")

            modified_params = {}
            feedback_text = None

            while True:
                selection = self._prompt("> ")

                if not selection:
                    break

                try:
                    sel_num = int(selection)

                    if feedback_enabled and sel_num == feedback_num:
                        self._log("")
                        self._log("Enter your feedback/guidance:")
                        feedback_text = self._prompt_multiline("> ")
                        if feedback_text:
                            self._log(f"Feedback recorded")
                        continue

                    if 1 <= sel_num <= len(params):
                        param = params[sel_num - 1]
                        self._log(f"Current value for '{param.label}': {param.metadata.get('current_value', 'N/A')}")
                        new_value = self._prompt("Enter new value: ")

                        # Try to parse as number
                        try:
                            if '.' in new_value:
                                new_value = float(new_value)
                            else:
                                new_value = int(new_value)
                        except ValueError:
                            pass

                        modified_params[param.id] = new_value
                        self._log(f"Set {param.label} = {new_value}")
                    else:
                        self._log_warning("Invalid selection")
                except ValueError:
                    self._log_warning("Please enter a number or press Enter to continue")

            return InteractionResponse(
                interaction_id=request.interaction_id,
                value=modified_params,
                custom_value=feedback_text
            )

        except (KeyboardInterrupt, EOFError):
            return InteractionResponse(
                interaction_id=request.interaction_id,
                cancelled=True
            )
