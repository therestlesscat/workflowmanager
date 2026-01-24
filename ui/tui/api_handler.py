"""
TUI API Interaction Handler

API-based interaction handler that stores requests for external handling.
Used by the REST API server mode.
"""

from typing import Optional

from contracts import (
    InteractionRequest,
    InteractionResponse,
    InteractionHandler,
)


class APIInteractionHandler(InteractionHandler):
    """
    API-based interaction handler.

    Instead of rendering UI, this handler stores the interaction request
    and returns a special response indicating that user input is needed.

    The workflow manager checks for this and returns control to the API caller.
    """

    def __init__(self):
        self.pending_request: Optional[InteractionRequest] = None

    def handle(self, request: InteractionRequest) -> InteractionResponse:
        """
        Store the request and return a 'pending' response.

        The workflow manager should check for this and pause execution.
        """
        self.pending_request = request

        # Return a response indicating we need external input
        return InteractionResponse(
            interaction_id=request.interaction_id,
            cancelled=False,
            # Special marker that workflow manager checks
            value="__AWAITING_INPUT__"
        )

    def get_pending_request(self) -> Optional[InteractionRequest]:
        """Get the pending interaction request for API response"""
        return self.pending_request

    def clear_pending(self):
        """Clear the pending request after it's been handled"""
        self.pending_request = None
