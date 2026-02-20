"""Schemas for virtual POST /workflow/{id}/interaction-history."""

from typing import Any, Dict, Optional

from pydantic import BaseModel, Field

from backend.virtual_server.api.models import VirtualResponseContext


class VirtualInteractionHistoryRequest(BaseModel):
    """Request to get interaction history from virtual database."""

    virtual_db: str = Field(
        ...,
        description="Base64-encoded gzip of virtual database JSON",
    )


class CompletedInteraction(BaseModel):
    """A completed interaction with request and response."""

    interaction_id: str
    request: Dict[str, Any] = Field(description="Full InteractionRequest data")
    response: Dict[str, Any] = Field(description="User response data")
    step_id: Optional[str] = None
    module_name: Optional[str] = None
    timestamp: Optional[str] = None


class VirtualInteractionHistoryResponse(BaseModel):
    """Response containing interaction history."""

    interactions: list[CompletedInteraction] = Field(
        default_factory=list,
        description="List of completed interactions",
    )
    pending_interaction: Optional[Dict[str, Any]] = Field(
        default=None,
        description="Current pending interaction if any",
    )
    context: VirtualResponseContext | None = Field(
        default=None,
        description="Virtual runtime context",
    )
