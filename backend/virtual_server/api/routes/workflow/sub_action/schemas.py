"""Schemas for virtual POST /workflow/sub-action."""

from typing import Any, Dict, Optional

from pydantic import BaseModel, Field


class VirtualSubActionRequest(BaseModel):
    """Request to execute a sub-action in virtual context."""

    workflow: Dict[str, Any] = Field(..., description="Full resolved workflow JSON")
    virtual_db: str = Field(..., description="Base64-encoded gzip of virtual database JSON")
    virtual_run_id: str = Field(..., description="Virtual workflow run ID")
    interaction_id: str = Field(..., description="ID of the current interaction")
    sub_action_id: str = Field(..., description="References sub_action.id in module schema")
    params: Dict[str, Any] = Field(default_factory=dict, description="Action-specific params")
    ai_config: Optional[Dict[str, Any]] = Field(
        default=None,
        description="Runtime override for AI configuration",
    )
    mock: bool = Field(
        default=True,
        description="If true, return mock data instead of real API calls",
    )
