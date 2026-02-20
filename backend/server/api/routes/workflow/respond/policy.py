"""Policy implementation for server POST /workflow/respond."""

from dataclasses import dataclass

from backend.workflow_engine.services.workflow.respond import RespondExecutionParams


@dataclass
class ServerRespondPolicy:
    """Server-specific policy for /workflow/respond orchestration."""

    workflow_run_id: str
    interaction_id: str
    response: object
    ai_config: dict

    def prepare(self, *, db, request_user_id: str) -> None:
        del db
        del request_user_id

    def build_execution_params(self, *, request_user_id: str) -> RespondExecutionParams:
        del request_user_id
        return RespondExecutionParams(
            workflow_run_id=self.workflow_run_id,
            interaction_id=self.interaction_id,
            response=self.response,
            ai_config=self.ai_config,
        )
