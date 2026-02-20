"""Policy implementation for server interaction generations endpoint."""

from dataclasses import dataclass
from typing import Any, Dict, Optional, Tuple


@dataclass
class ServerInteractionGenerationsPolicy:
    """Server-specific URL/item mapping for generation history."""

    def build_item(
        self,
        *,
        db: Any,
        workflow_run_id: Optional[str],
        item: Dict[str, Any],
    ) -> Tuple[Optional[str], Optional[Dict[str, Any]]]:
        content_id = item.get("generated_content_id")
        if not content_id:
            return None, None

        if item.get("local_path") and item.get("extension") and workflow_run_id:
            extension = item.get("extension")
            url = f"/workflow/{workflow_run_id}/media/{content_id}.{extension}"
            content_item: Dict[str, Any] = {
                "content_id": content_id,
                "url": url,
                "content_type": item.get("content_type"),
            }

            preview_id = item.get("preview_content_id")
            if preview_id:
                preview = db.content_repo.get_content_by_id(preview_id)
                if preview:
                    preview_content_id = preview.get("generated_content_id")
                    preview_extension = preview.get("extension")
                    if preview_content_id and preview_extension:
                        content_item["preview"] = {
                            "content_id": preview_content_id,
                            "url": (
                                f"/workflow/{workflow_run_id}/media/"
                                f"{preview_content_id}.{preview_extension}"
                            ),
                            "content_type": preview.get("content_type"),
                        }

            return url, content_item

        provider_url = item.get("provider_url")
        if not provider_url:
            return None, None

        return provider_url, {
            "content_id": content_id,
            "url": provider_url,
            "content_type": item.get("content_type"),
        }
