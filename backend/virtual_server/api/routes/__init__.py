"""
Virtual Server API routes.
"""

from .workflow import router as workflow_router
from .workflow.start import router as workflow_start_router
from .workflow.respond import router as workflow_respond_router
from .workflow.resume.confirm import router as workflow_resume_confirm_router
from .workflow.sub_action import router as workflow_sub_action_router
from .workflow.generations import router as workflow_generations_router
from .workflow.state.v2 import router as workflow_state_v2_router
from .workflow.interaction_history import router as workflow_interaction_history_router
from .workflow.media.preview import router as workflow_media_preview_router

__all__ = [
    'workflow_router',
    'workflow_start_router',
    'workflow_respond_router',
    'workflow_resume_confirm_router',
    'workflow_sub_action_router',
    'workflow_generations_router',
    'workflow_state_v2_router',
    'workflow_interaction_history_router',
    'workflow_media_preview_router',
]
