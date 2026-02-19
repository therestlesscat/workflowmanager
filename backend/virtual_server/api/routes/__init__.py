"""
Virtual Server API routes.
"""

from .workflow import router as workflow_router
from .workflow.start import router as workflow_start_router
from .workflow.respond import router as workflow_respond_router

__all__ = ['workflow_router', 'workflow_start_router', 'workflow_respond_router']
