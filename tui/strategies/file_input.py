"""
FileInputStrategy - Handles file input interactions.
"""

from contracts import InteractionRequest, InteractionResponse
from .base import InteractionStrategy
from ..colors import Colors


class FileInputStrategy(InteractionStrategy):
    """Strategy for handling file input interactions."""

    def handle(self, request: InteractionRequest) -> InteractionResponse:
        """Handle file input interaction."""
        try:
            # Display prompt
            self._log("")
            if request.title:
                self._log(f"{request.title}")
            if request.description:
                self._log(f"{Colors.DIM}{request.description}{Colors.RESET}")
            self._log("")

            # Show extra options (jump back)
            if request.extra_options:
                for i, opt in enumerate(request.extra_options, 1):
                    self._log(f"  {i}. {opt.label}")
                self._log("")

            # Get file path input
            prompt_text = request.prompt or "Enter file path"
            while True:
                user_input = self._prompt(f"{prompt_text}: ")

                if not user_input:
                    self._log_warning("Please enter a file path.")
                    continue

                # Check if input matches an extra option number
                if request.extra_options:
                    try:
                        sel = int(user_input)
                        if 1 <= sel <= len(request.extra_options):
                            opt = request.extra_options[sel - 1]
                            return InteractionResponse(
                                interaction_id=request.interaction_id,
                                selected_options=[{
                                    "id": opt.id,
                                    "label": opt.label,
                                    "metadata": opt.metadata
                                }]
                            )
                    except ValueError:
                        pass  # Not a number, treat as file path

                # Return the file path
                return InteractionResponse(
                    interaction_id=request.interaction_id,
                    value=user_input
                )

        except (KeyboardInterrupt, EOFError):
            return InteractionResponse(
                interaction_id=request.interaction_id,
                cancelled=True
            )
