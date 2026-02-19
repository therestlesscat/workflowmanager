"""Schemas for virtual POST /workflow/start."""

from typing import Any, Dict, Optional

from pydantic import BaseModel, Field


class VirtualStartRequest(BaseModel):
    """Request to start virtual module execution."""

    workflow: Dict[str, Any] = Field(..., description="Full resolved workflow JSON")
    virtual_db: Optional[str] = Field(
        default=None,
        description="Base64-encoded gzip of virtual database JSON. If null, creates fresh state.",
    )
    target_step_id: str = Field(..., description="Step ID containing target module")
    target_module_name: str = Field(..., description="Module name to execute")
    mock: bool = Field(
        default=True,
        description="If true, modules return mock data instead of making real API calls. Used for preview mode in the editor.",
    )
    capabilities: list[str] = Field(
        default_factory=list,
        description="Client capabilities used to select executable resolved workflow version.",
    )
