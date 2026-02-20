"""Schemas for virtual POST /workflow/{id}/media/preview."""

from pydantic import BaseModel

from backend.virtual_server.api.models import VirtualResponseContext
from backend.workflow_engine.models import MediaPreviewRequest


class VirtualResolutionResponse(BaseModel):
    """Resolution information."""

    width: int
    height: int
    megapixels: float


class VirtualCreditsResponse(BaseModel):
    """Credit information."""

    credits: float
    cost_per_credit: float
    total_cost_usd: float
    num_images: int
    credits_per_image: float
    cost_per_image_usd: float


class VirtualMediaPreviewResponse(BaseModel):
    """Response for media preview."""

    resolution: VirtualResolutionResponse
    credits: VirtualCreditsResponse
    context: VirtualResponseContext | None = None


VirtualMediaPreviewRequest = MediaPreviewRequest
