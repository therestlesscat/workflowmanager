"""Schemas for virtual POST /workflow/{id}/resume/confirm."""

from typing import Any, Dict

from pydantic import BaseModel, Field


class VirtualResumeConfirmRequest(BaseModel):
    """Request to resume virtual workflow with updated workflow."""

    workflow: Dict[str, Any] = Field(
        ..., description="Full resolved workflow JSON (potentially updated)"
    )
    virtual_db: str = Field(
        ...,
        description="Base64-encoded gzip of virtual database JSON from previous response",
    )
    target_step_id: str = Field(..., description="Step ID containing target module")
    target_module_name: str = Field(..., description="Module name to execute up to")
    mock: bool = Field(
        default=True,
        description="If true, modules return mock data instead of making real API calls.",
    )
    capabilities: list[str] = Field(
        default_factory=list,
        description="Client capabilities used to select executable resolved workflow version.",
    )
