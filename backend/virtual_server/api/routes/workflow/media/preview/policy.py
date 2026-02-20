"""Policy implementation for virtual POST /workflow/{id}/media/preview."""

from dataclasses import dataclass

from .schemas import (
    VirtualCreditsResponse,
    VirtualMediaPreviewResponse,
    VirtualResolutionResponse,
)


@dataclass
class VirtualMediaPreviewPolicy:
    """Virtual-specific response mapping for media preview."""

    def build_response(self, *, preview_info) -> VirtualMediaPreviewResponse:
        return VirtualMediaPreviewResponse(
            resolution=VirtualResolutionResponse(
                width=preview_info.resolution.width,
                height=preview_info.resolution.height,
                megapixels=preview_info.resolution.megapixels,
            ),
            credits=VirtualCreditsResponse(
                credits=preview_info.credits.credits,
                cost_per_credit=preview_info.credits.cost_per_credit,
                total_cost_usd=preview_info.credits.total_cost_usd,
                num_images=preview_info.credits.num_images,
                credits_per_image=preview_info.credits.credits_per_image,
                cost_per_image_usd=preview_info.credits.cost_per_image_usd,
            ),
        )
