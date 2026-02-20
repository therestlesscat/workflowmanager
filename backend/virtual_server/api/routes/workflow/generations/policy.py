"""Policy implementation for virtual interaction generations endpoint."""

from dataclasses import dataclass
from typing import Any, Dict, Optional, Tuple


@dataclass
class VirtualInteractionGenerationsPolicy:
    """Virtual-specific URL/item mapping for generation history."""

    def build_item(
        self,
        *,
        db: Any,
        workflow_run_id: Optional[str],
        item: Dict[str, Any],
    ) -> Tuple[Optional[str], Optional[Dict[str, Any]]]:
        del db, workflow_run_id

        content_id = item.get("generated_content_id")
        provider_url = item.get("provider_url", "")
        if not content_id or not provider_url:
            return None, None

        return provider_url, {
            "content_id": content_id,
            "url": provider_url,
            "content_type": item.get("content_type"),
        }
