"""Policy implementation for server POST /workflow/{id}/media/preview."""

from dataclasses import dataclass

from pydantic import BaseModel


class ResolutionResponse(BaseModel):
    """Resolution information in response."""

    width: int
    height: int
    megapixels: float


class CreditsResponse(BaseModel):
    """Credit information in response."""

    credits: float
    cost_per_credit: float
    total_cost_usd: float
    num_images: int
    credits_per_image: float
    cost_per_image_usd: float


class MediaPreviewResponse(BaseModel):
    """Response body for media preview endpoint."""

    resolution: ResolutionResponse
    credits: CreditsResponse


@dataclass
class ServerMediaPreviewPolicy:
    """Server-specific response mapping for media preview."""

    def build_response(self, *, preview_info) -> MediaPreviewResponse:
        return MediaPreviewResponse(
            resolution=ResolutionResponse(
                width=preview_info.resolution.width,
                height=preview_info.resolution.height,
                megapixels=preview_info.resolution.megapixels,
            ),
            credits=CreditsResponse(
                credits=preview_info.credits.credits,
                cost_per_credit=preview_info.credits.cost_per_credit,
                total_cost_usd=preview_info.credits.total_cost_usd,
                num_images=preview_info.credits.num_images,
                credits_per_image=preview_info.credits.credits_per_image,
                cost_per_image_usd=preview_info.credits.cost_per_image_usd,
            ),
        )
