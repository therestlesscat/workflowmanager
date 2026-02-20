"""Schemas for virtual POST /workflow/{id}/interaction/{id}/generations."""

from pydantic import BaseModel, Field

from backend.virtual_server.api.models import VirtualResponseContext


class VirtualGenerationsRequest(BaseModel):
    """Request to get generations in virtual context."""

    virtual_db: str = Field(..., description="Base64-encoded gzip of virtual database JSON")
    content_type: str = Field(
        ...,
        description="Content type to filter by (e.g., 'image', 'video')",
    )


class VirtualGenerationsResponse(BaseModel):
    """Response containing generations for an interaction."""

    generations: list = Field(default_factory=list, description="List of generation results")
    context: VirtualResponseContext | None = Field(
        default=None,
        description="Virtual runtime context",
    )
