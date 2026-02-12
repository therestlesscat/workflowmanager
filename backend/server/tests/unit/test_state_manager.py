"""
Unit tests for StateManager
"""

import pytest
import os
import json
from backend.workflow_engine.engine.state_manager import StateManager


@pytest.mark.unit
class TestStateManager:
    """Test StateManager functionality"""

    def test_set_and_get(self, state_manager):
        """Test setting and getting state variables"""
        state_manager.set("key1", "value1")
        state_manager.set("key2", 42)

        assert state_manager.get("key1") == "value1"
        assert state_manager.get("key2") == 42

    def test_get_default(self, state_manager):
        """Test getting non-existent key returns default"""
        assert state_manager.get("nonexistent") is None
        assert state_manager.get("nonexistent", "default") == "default"

    def test_has(self, state_manager):
        """Test checking if state variable exists"""
        state_manager.set("exists", "value")

        assert state_manager.has("exists") is True
        assert state_manager.has("nonexistent") is False

    def test_delete(self, state_manager):
        """Test deleting state variables"""
        state_manager.set("to_delete", "value")
        assert state_manager.has("to_delete")

        state_manager.delete("to_delete")
        assert not state_manager.has("to_delete")

    def test_step_outputs(self, state_manager):
        """Test saving and retrieving step outputs"""
        step_output = {"result": "success", "count": 10}

        state_manager.save_step_output("step1", step_output)

        retrieved = state_manager.get_step_output("step1")
        assert retrieved == step_output

    def test_has_step_output(self, state_manager):
        """Test checking if step output exists"""
        state_manager.save_step_output("step1", {"data": "value"})

        assert state_manager.has_step_output("step1") is True
        assert state_manager.has_step_output("step2") is False

    def test_get_all_state(self, state_manager):
        """Test getting all state variables"""
        state_manager.set("key1", "value1")
        state_manager.set("key2", "value2")

        all_state = state_manager.get_all_state()

        assert "key1" in all_state
        assert "key2" in all_state
        assert all_state["key1"] == "value1"

    def test_get_all_step_outputs(self, state_manager):
        """Test getting all step outputs"""
        state_manager.save_step_output("step1", {"data1": "value1"})
        state_manager.save_step_output("step2", {"data2": "value2"})

        all_outputs = state_manager.get_all_step_outputs()

        assert "step1" in all_outputs
        assert "step2" in all_outputs

    def test_persistence(self, temp_dir):
        """Test state persistence to disk"""
        state_path = os.path.join(temp_dir, "test_state.json")

        # Create state manager and add data
        sm1 = StateManager(storage_path=state_path)
        sm1.set("key1", "value1")
        sm1.save_step_output("step1", {"data": "value"})
        sm1.persist_to_disk()

        # Verify file was created
        assert os.path.exists(state_path)

        # Load in new state manager
        sm2 = StateManager(storage_path=state_path)

        assert sm2.get("key1") == "value1"
        assert sm2.get_step_output("step1") == {"data": "value"}

    def test_clear(self, state_manager):
        """Test clearing all state"""
        state_manager.set("key1", "value1")
        state_manager.save_step_output("step1", {"data": "value"})

        state_manager.clear()

        assert state_manager.get_all_state() == {}
        assert state_manager.get_all_step_outputs() == {}

    def test_complex_data_types(self, state_manager):
        """Test storing complex data types"""
        complex_data = {
            "list": [1, 2, 3],
            "dict": {"nested": "value"},
            "bool": True,
            "none": None
        }

        state_manager.set("complex", complex_data)
        retrieved = state_manager.get("complex")

        assert retrieved == complex_data
        assert retrieved["list"] == [1, 2, 3]
        assert retrieved["dict"]["nested"] == "value"
