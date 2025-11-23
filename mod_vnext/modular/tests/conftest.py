"""
Pytest configuration and shared fixtures
"""

import pytest
import tempfile
import os
import json
from pathlib import Path

# Add parent directory to path for imports
import sys
sys.path.insert(0, str(Path(__file__).parent.parent))

from engine.state_manager import StateManager
from engine.parameter_resolver import ParameterResolver
from engine.execution_context import ExecutionContext
from engine.module_registry import ModuleRegistry


@pytest.fixture
def temp_dir():
    """Create a temporary directory for test files"""
    with tempfile.TemporaryDirectory() as tmpdir:
        yield tmpdir


@pytest.fixture
def state_manager(temp_dir):
    """Create a StateManager instance with temp storage"""
    state_path = os.path.join(temp_dir, "test_state.json")
    return StateManager(storage_path=state_path)


@pytest.fixture
def parameter_resolver(state_manager):
    """Create a ParameterResolver instance"""
    return ParameterResolver(state_manager)


@pytest.fixture
def execution_context(state_manager, parameter_resolver):
    """Create an ExecutionContext instance"""
    return ExecutionContext(
        state_manager=state_manager,
        parameter_resolver=parameter_resolver
    )


@pytest.fixture
def module_registry():
    """Create an empty ModuleRegistry instance"""
    return ModuleRegistry()


@pytest.fixture
def sample_state_data():
    """Sample state data for testing"""
    return {
        "user_name": "Test User",
        "project_name": "Test Project",
        "duration": 30,
        "nested": {
            "level1": {
                "level2": "deep_value"
            }
        }
    }


@pytest.fixture
def sample_module_outputs():
    """Sample module outputs for testing parameter resolution"""
    return {
        "greeting": "Hello, World!",
        "count": 42,
        "items": ["a", "b", "c"],
        "nested": {
            "key": "value"
        }
    }


@pytest.fixture
def sample_workflow_json(temp_dir):
    """Create a sample workflow JSON file"""
    workflow = {
        "workflow": {
            "name": "test_workflow",
            "version": "1.0"
        },
        "steps": [
            {
                "step_id": "step1",
                "description": "Test step",
                "modules": []
            }
        ]
    }

    workflow_path = os.path.join(temp_dir, "test_workflow.json")
    with open(workflow_path, 'w') as f:
        json.dump(workflow, f)

    return workflow_path
