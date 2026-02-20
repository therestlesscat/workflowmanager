"""Schemas for virtual POST /workflow/generations."""

from pydantic import BaseModel, Field


class VirtualGenerationsRequest(BaseModel):
    """Request to get generations in virtual context."""

    virtual_db: str = Field(..., description="Base64-encoded gzip of virtual database JSON")
    virtual_run_id: str = Field(..., description="Virtual workflow run ID")
    interaction_id: str = Field(..., description="ID of the interaction")
    content_type: str = Field(
        ...,
        description="Content type to filter by (e.g., 'image', 'video')",
    )


class VirtualGenerationsResponse(BaseModel):
    """Response containing generations for an interaction."""

    generations: list = Field(default_factory=list, description="List of generation results")
