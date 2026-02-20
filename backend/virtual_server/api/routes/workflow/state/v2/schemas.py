"""Schemas for virtual POST /workflow/{id}/state/v2."""

from typing import Any, Dict

from pydantic import BaseModel, Field

from backend.virtual_server.api.models import VirtualResponseContext


class VirtualStateV2Request(BaseModel):
    """Request to get state from virtual database."""

    virtual_db: str = Field(
        ...,
        description="Base64-encoded gzip of virtual database JSON",
    )


class VirtualStateV2Response(BaseModel):
    """Response containing wrapped workflow state."""

    workflow_run_id: str = Field(..., description="Virtual workflow run ID")
    state: Dict[str, Any] = Field(default_factory=dict, description="Workflow state payload")
    context: VirtualResponseContext | None = Field(
        default=None,
        description="Virtual runtime context",
    )
