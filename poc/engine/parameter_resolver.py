"""
Parameter Resolver - Resolves parameter references like $state.key, $module.output
"""

from typing import Dict, Any, Optional
from .state_manager import StateManager


class ParameterResolver:
    """
    Resolves parameter references in workflow configurations.

    Supports the following reference formats:
    - $state.key                 - Get from workflow state
    - $module.output_name        - Get from previous module output
    - $step.step_id.key          - Get from specific step's output
    - $env.VAR_NAME             - Get from environment variable (future)
    - $config.key               - Get from workflow config (future)
    """

    def __init__(self, state_manager: StateManager):
        """
        Initialize parameter resolver

        Args:
            state_manager: StateManager instance for state access
        """
        self.state = state_manager

    def resolve(self, value: Any, module_outputs: Dict[str, Any] = None) -> Any:
        """
        Recursively resolve parameter references

        Args:
            value: Value to resolve (can be string, dict, list, or primitive)
            module_outputs: Dictionary of outputs from previous modules in current step

        Returns:
            Resolved value with all references replaced
        """
        if module_outputs is None:
            module_outputs = {}

        if isinstance(value, str):
            return self._resolve_string(value, module_outputs)
        elif isinstance(value, dict):
            return {k: self.resolve(v, module_outputs) for k, v in value.items()}
        elif isinstance(value, list):
            return [self.resolve(item, module_outputs) for item in value]
        else:
            # Primitive types (int, float, bool, None) pass through
            return value

    def _resolve_string(self, value: str, module_outputs: Dict[str, Any]) -> Any:
        """
        Resolve a string reference

        Args:
            value: String value to resolve
            module_outputs: Module outputs dictionary

        Returns:
            Resolved value (can be any type)
        """
        # If doesn't start with $, it's a literal string
        if not value.startswith('$'):
            return value

        # Parse reference: $scope.path
        parts = value[1:].split('.', 1)
        scope = parts[0]
        path = parts[1] if len(parts) > 1 else None

        # Resolve based on scope
        if scope == 'state':
            return self._resolve_state(path)
        elif scope == 'module':
            return self._resolve_module(path, module_outputs)
        elif scope == 'step':
            return self._resolve_step(path)
        else:
            # Unknown scope, return as-is
            return value

    def _resolve_state(self, path: Optional[str]) -> Any:
        """
        Resolve $state.key reference

        Args:
            path: Dot-separated path to navigate (e.g., 'user.name')

        Returns:
            Value from state
        """
        if path is None:
            # $state with no path returns entire state
            return self.state.get_all_state()

        # Navigate nested path
        obj = self.state.get_all_state()
        return self._navigate_path(obj, path)

    def _resolve_module(self, path: Optional[str], module_outputs: Dict[str, Any]) -> Any:
        """
        Resolve $module.output_name reference

        Args:
            path: Dot-separated path to navigate
            module_outputs: Module outputs dictionary

        Returns:
            Value from module outputs
        """
        if path is None:
            # $module with no path returns all module outputs
            return module_outputs

        # Navigate nested path
        return self._navigate_path(module_outputs, path)

    def _resolve_step(self, path: Optional[str]) -> Any:
        """
        Resolve $step.step_id.key reference

        Args:
            path: Path in format 'step_id.key.nested'

        Returns:
            Value from step output
        """
        if path is None:
            # $step with no path returns all step outputs
            return self.state.get_all_step_outputs()

        # First part is step_id, rest is path within that step's output
        parts = path.split('.', 1)
        step_id = parts[0]
        remaining_path = parts[1] if len(parts) > 1 else None

        step_output = self.state.get_step_output(step_id)

        if remaining_path is None:
            return step_output

        return self._navigate_path(step_output, remaining_path)

    def _navigate_path(self, obj: Any, path: str) -> Any:
        """
        Navigate a dot-separated path through nested dictionaries/lists

        Args:
            obj: Object to navigate
            path: Dot-separated path (e.g., 'user.address.city')

        Returns:
            Value at path, or None if path doesn't exist
        """
        if path == '':
            return obj

        parts = path.split('.')
        current = obj

        for part in parts:
            if isinstance(current, dict):
                current = current.get(part)
            elif isinstance(current, list):
                try:
                    index = int(part)
                    current = current[index]
                except (ValueError, IndexError):
                    return None
            else:
                return None

            if current is None:
                return None

        return current
