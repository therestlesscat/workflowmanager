"""Virtual API response models for virtual execution endpoints."""

from typing import Any, Dict, Optional

from pydantic import BaseModel

from backend.workflow_engine.models import WorkflowResponse


class VirtualResponseContext(BaseModel):
    """Virtual execution context fields used by editor runtime."""

    virtual_run_id: str = ""
    virtual_db: Optional[str] = None
    state: Optional[Dict[str, Any]] = None

    @classmethod
    def build(
        cls,
        *,
        virtual_run_id: str,
        db: Any | None = None,
        virtual_db: Optional[str] = None,
        state: Optional[Dict[str, Any]] = None,
        include_state: bool = True,
    ) -> "VirtualResponseContext":
        """Build context from explicit values or a virtual database handle."""

        if db is not None:
            if virtual_db is None:
                virtual_db = db.export_state()
            if include_state and state is None and virtual_run_id:
                state = db.state_repo.get_module_outputs(virtual_run_id)

        return cls(
            virtual_run_id=virtual_run_id,
            virtual_db=virtual_db,
            state=state,
        )


class VirtualWorkflowResponse(WorkflowResponse):
    """Response from virtual workflow endpoints."""

    context: Optional[VirtualResponseContext] = None
