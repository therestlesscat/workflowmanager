"""Policy-driven media preview use case shared by API layers."""

from dataclasses import dataclass
from typing import Any, Dict, Protocol

from backend.workflow_engine.modules.media import MediaProviderRegistry


@dataclass
class MediaPreviewParams:
    """Normalized inputs for media preview calculation."""

    provider: str
    action_type: str
    params: Dict[str, Any]


class MediaPreviewPolicy(Protocol):
    """Policy contract for runtime-specific preview response mapping."""

    def build_response(self, *, preview_info: Any) -> Any:
        """Map provider preview info into endpoint response shape."""


class MediaPreviewUseCase:
    """Shared media preview orchestration with pluggable response policy."""

    def run(
        self,
        *,
        params: MediaPreviewParams,
        policy: MediaPreviewPolicy,
    ) -> Any:
        provider = MediaProviderRegistry.get(params.provider)
        preview_info = provider.get_preview_info(
            action_type=params.action_type,
            params=params.params,
        )
        return policy.build_response(preview_info=preview_info)
