"""Policy-driven interaction generations use case shared by API layers."""

from dataclasses import dataclass
from typing import Any, Dict, List, Optional, Protocol, Tuple


@dataclass
class InteractionGenerationsParams:
    """Normalized inputs for interaction generations retrieval."""

    interaction_id: str
    content_type: str
    workflow_run_id: Optional[str] = None


class InteractionGenerationsPolicy(Protocol):
    """Policy contract for runtime-specific generation URL mapping."""

    def build_item(
        self,
        *,
        db: Any,
        workflow_run_id: Optional[str],
        item: Dict[str, Any],
    ) -> Tuple[Optional[str], Optional[Dict[str, Any]]]:
        """Map raw content item into URL + response item."""


class InteractionGenerationsUseCase:
    """Shared interaction generations retrieval and mapping orchestration."""

    def run(
        self,
        *,
        db: Any,
        params: InteractionGenerationsParams,
        policy: InteractionGenerationsPolicy,
    ) -> List[Dict[str, Any]]:
        generations = db.content_repo.get_generations_for_interaction(
            params.interaction_id,
            content_type=params.content_type,
        )

        result: List[Dict[str, Any]] = []
        for gen in generations:
            raw_content_items = gen.get("content_items", [])
            if gen.get("status") != "completed" or not raw_content_items:
                continue

            urls: List[str] = []
            content_items: List[Dict[str, Any]] = []
            for item in raw_content_items:
                url, mapped_item = policy.build_item(
                    db=db,
                    workflow_run_id=params.workflow_run_id,
                    item=item,
                )
                if not url or not mapped_item:
                    continue
                urls.append(url)
                content_items.append(mapped_item)

            result.append(
                {
                    "urls": urls,
                    "metadata_id": gen.get("content_generation_metadata_id"),
                    "content_ids": [
                        item.get("generated_content_id") for item in raw_content_items
                    ],
                    "content_items": content_items,
                    "prompt_id": gen.get("prompt_id"),
                    "provider": gen.get("provider"),
                    "request_params": gen.get("request_params", {}),
                }
            )

        return result
