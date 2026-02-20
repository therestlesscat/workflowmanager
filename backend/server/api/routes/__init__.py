"""
Route modules for the Workflow API.

Each module contains related endpoints that are mounted on the main app.
"""

from .execution import router as execution_router
from .workflow.start import router as workflow_start_router
from .workflow.respond import router as workflow_respond_router
from .workflow.resume.confirm import router as workflow_resume_confirm_router
from .workflow.sub_action import router as workflow_sub_action_router
from .workflow.interaction.generations import router as workflow_interaction_generations_router
from .workflow.interaction_history import router as workflow_interaction_history_router
from .workflow.media.preview import router as workflow_media_preview_router
from .workflow.state.v2 import router as workflow_state_v2_router
from .streaming import router as streaming_router
from .state import router as state_router
from .management import router as management_router
from .files import router as files_router
from .listing import router as listing_router
from .tasks import router as tasks_router
from .models import router as models_router
from . import auth

__all__ = [
    "auth",
    "workflow_start_router",
    "workflow_respond_router",
    "workflow_resume_confirm_router",
    "workflow_sub_action_router",
    "workflow_interaction_generations_router",
    "workflow_interaction_history_router",
    "workflow_media_preview_router",
    "workflow_state_v2_router",
    "execution_router",
    "streaming_router",
    "state_router",
    "management_router",
    "files_router",
    "listing_router",
    "tasks_router",
    "models_router",
]
