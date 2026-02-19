"""Schemas for virtual POST /workflow/respond."""

from typing import Any, Dict

from pydantic import BaseModel, Field

from backend.workflow_engine.models import InteractionResponseData


class VirtualRespondRequest(BaseModel):
    """Request to respond to virtual interaction."""

    workflow: Dict[str, Any] = Field(..., description="Full resolved workflow JSON")
    virtual_db: str = Field(
        ...,
        description="Base64-encoded gzip of virtual database JSON from start response",
    )
    virtual_run_id: str = Field(..., description="Virtual run ID from start response")
    target_step_id: str = Field(..., description="Step ID containing target module")
    target_module_name: str = Field(..., description="Module name")
    interaction_id: str = Field(..., description="Interaction ID from start response")
    response: InteractionResponseData = Field(
        ..., description="User's response to the interaction"
    )
    mock: bool = Field(
        default=True,
        description="If true, modules return mock data instead of making real API calls.",
    )
    capabilities: list[str] = Field(
        default_factory=list,
        description="Client capabilities used to select executable resolved workflow version.",
    )
