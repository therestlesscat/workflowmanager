"""
Unit tests for ParameterResolver
"""

import pytest


@pytest.mark.unit
class TestParameterResolver:
    """Test ParameterResolver functionality"""

    def test_resolve_literal_string(self, parameter_resolver):
        """Test that non-reference strings pass through unchanged"""
        assert parameter_resolver.resolve("hello") == "hello"
        assert parameter_resolver.resolve("123") == "123"

    def test_resolve_primitives(self, parameter_resolver):
        """Test that primitive types pass through unchanged"""
        assert parameter_resolver.resolve(42) == 42
        assert parameter_resolver.resolve(3.14) == 3.14
        assert parameter_resolver.resolve(True) is True
        assert parameter_resolver.resolve(None) is None

    def test_resolve_state_reference(self, parameter_resolver, state_manager):
        """Test resolving $state.key references"""
        state_manager.set("user_name", "Alice")
        state_manager.set("count", 42)

        assert parameter_resolver.resolve("$state.user_name") == "Alice"
        assert parameter_resolver.resolve("$state.count") == 42

    def test_resolve_nested_state_reference(self, parameter_resolver, state_manager):
        """Test resolving nested $state references"""
        state_manager.set("user", {"name": "Alice", "age": 30})

        assert parameter_resolver.resolve("$state.user.name") == "Alice"
        assert parameter_resolver.resolve("$state.user.age") == 30

    def test_resolve_deep_nested_state(self, parameter_resolver, state_manager):
        """Test resolving deeply nested state"""
        state_manager.set("data", {
            "level1": {
                "level2": {
                    "level3": "deep_value"
                }
            }
        })

        assert parameter_resolver.resolve("$state.data.level1.level2.level3") == "deep_value"

    def test_resolve_module_reference(self, parameter_resolver):
        """Test resolving $module.output references"""
        module_outputs = {
            "result": "success",
            "count": 10
        }

        assert parameter_resolver.resolve("$module.result", module_outputs) == "success"
        assert parameter_resolver.resolve("$module.count", module_outputs) == 10

    def test_resolve_nested_module_reference(self, parameter_resolver):
        """Test resolving nested $module references"""
        module_outputs = {
            "user": {"name": "Bob", "id": 123}
        }

        assert parameter_resolver.resolve("$module.user.name", module_outputs) == "Bob"
        assert parameter_resolver.resolve("$module.user.id", module_outputs) == 123

    def test_resolve_step_reference(self, parameter_resolver, state_manager):
        """Test resolving $step.step_id.key references"""
        state_manager.save_step_output("step1", {
            "result": "completed",
            "data": {"value": 42}
        })

        assert parameter_resolver.resolve("$step.step1.result") == "completed"
        assert parameter_resolver.resolve("$step.step1.data.value") == 42

    def test_resolve_list(self, parameter_resolver, state_manager):
        """Test resolving lists with references"""
        state_manager.set("name", "Alice")

        result = parameter_resolver.resolve(["hello", "$state.name", 42])

        assert result == ["hello", "Alice", 42]

    def test_resolve_dict(self, parameter_resolver, state_manager):
        """Test resolving dicts with references"""
        state_manager.set("user_name", "Alice")
        state_manager.set("user_age", 30)

        result = parameter_resolver.resolve({
            "name": "$state.user_name",
            "age": "$state.user_age",
            "literal": "value"
        })

        assert result == {
            "name": "Alice",
            "age": 30,
            "literal": "value"
        }

    def test_resolve_nested_structures(self, parameter_resolver, state_manager):
        """Test resolving deeply nested structures"""
        state_manager.set("name", "Alice")
        state_manager.set("count", 5)

        result = parameter_resolver.resolve({
            "user": {
                "name": "$state.name",
                "items": ["$state.count", 10, 15]
            },
            "literal": "value"
        })

        assert result == {
            "user": {
                "name": "Alice",
                "items": [5, 10, 15]
            },
            "literal": "value"
        }

    def test_resolve_nonexistent_state(self, parameter_resolver):
        """Test resolving non-existent state returns None"""
        result = parameter_resolver.resolve("$state.nonexistent")
        assert result is None

    def test_resolve_nonexistent_module_output(self, parameter_resolver):
        """Test resolving non-existent module output returns None"""
        result = parameter_resolver.resolve("$module.nonexistent", {})
        assert result is None

    def test_resolve_array_index(self, parameter_resolver, state_manager):
        """Test resolving array indices in paths"""
        state_manager.set("items", ["first", "second", "third"])

        assert parameter_resolver.resolve("$state.items.0") == "first"
        assert parameter_resolver.resolve("$state.items.1") == "second"
        assert parameter_resolver.resolve("$state.items.2") == "third"

    def test_resolve_unknown_scope(self, parameter_resolver):
        """Test that unknown scopes return the original string"""
        result = parameter_resolver.resolve("$unknown.key")
        assert result == "$unknown.key"

    def test_resolve_empty_path(self, parameter_resolver, state_manager):
        """Test resolving reference with no path returns entire scope"""
        state_manager.set("key1", "value1")
        state_manager.set("key2", "value2")

        # $state with no path should return all state
        result = parameter_resolver.resolve("$state")
        assert isinstance(result, dict)
        assert result["key1"] == "value1"
