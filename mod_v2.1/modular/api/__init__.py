"""
Workflow REST API

Stateless workflow processor with MongoDB event store.

Components:
- DatabaseProvider: MongoDB event store
- WorkflowProcessor: Stateless workflow execution
- workflow_api: FastAPI routes
- cli_client: Command-line client

Usage:
    # Run API server
    python -m api.workflow_api

    # Run CLI client (direct mode)
    python -m api.cli_client --project /path/to/project --workflow /path/to/workflow.json

    # Run CLI client (HTTP mode)
    python -m api.cli_client --project /path/to/project --workflow /path/to/workflow.json --api-url http://localhost:8000
"""

from .database_provider import DatabaseProvider, EventType
from .workflow_processor import WorkflowProcessor
from .models import (
    WorkflowStatus,
    WorkflowResponse,
    WorkflowProgress,
    InteractionRequest,
    InteractionResponseData,
)

__all__ = [
    'DatabaseProvider',
    'EventType',
    'WorkflowProcessor',
    'WorkflowStatus',
    'WorkflowResponse',
    'WorkflowProgress',
    'InteractionRequest',
    'InteractionResponseData',
]

# Lazy import for app and router to avoid import errors when FastAPI not installed
def get_app():
    from .workflow_api import app
    return app

def get_router():
    from .workflow_api import router
    return router
