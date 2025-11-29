"""
Parameter Resolver - Resolves parameter references like $state.key, $module.output
"""

import re
import os
import json
from typing import Dict, Any, Optional
from .state_manager import StateManager


class ParameterResolver:
    """
    Resolves parameter references in workflow configurations.

    Supports the following reference formats:
    - $state.key                 - Get from workflow state
    - $module.output_name        - Get from previous module output
    - $step.step_id.key          - Get from specific step's output
    - $config.key               - Get from workflow config
    - $env.VAR_NAME             - Get from environment variable (future)
    - {"$ref": "path", "type": "text|json"} - Load content from external file

    Supports both pure references and embedded references:
    - Pure: "$state.user_name" -> returns the value directly (can be any type)
    - Embedded: "Hello $state.user_name!" -> returns interpolated string
    """

    def __init__(self, state_manager: StateManager, base_dir: str = '.', config: Dict[str, Any] = None):
        """
        Initialize parameter resolver

        Args:
            state_manager: StateManager instance for state access
            base_dir: Base directory for resolving file references (typically workflow directory)
            config: Workflow configuration dictionary
        """
        self.state = state_manager
        self.base_dir = base_dir
        self.config = config or {}
        self._file_cache = {}  # Cache for loaded files to avoid repeated disk I/O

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

        # Check for $ref pattern before other type checking
        if isinstance(value, dict) and '$ref' in value:
            ref_path = value['$ref']
            ref_type = value.get('type', 'text')

            # Validate $ref value
            if not isinstance(ref_path, str):
                raise ValueError(f"$ref value must be a string, got {type(ref_path).__name__}")
            if ref_type not in ('text', 'json'):
                raise ValueError(f"$ref type must be 'text' or 'json', got '{ref_type}'")

            loaded_content = self._load_file_reference(ref_path, ref_type)

            # Check if there's metadata to preserve (like cache_ttl)
            # If so, return a dict with content and metadata
            cache_ttl = value.get('cache_ttl')
            if cache_ttl is not None:
                return {
                    'content': loaded_content,
                    'type': ref_type,
                    'cache_ttl': cache_ttl
                }

            return loaded_content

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
        Resolve a string with parameter references

        Handles two cases:
        1. Pure reference: "$state.key" -> returns the actual value (can be any type)
        2. Embedded references: "Text $state.key more text" -> returns interpolated string
        3. Escape: "$$state.key" -> literal "$state.key" (not resolved)

        Args:
            value: String value to resolve
            module_outputs: Module outputs dictionary

        Returns:
            Resolved value (pure reference returns any type, embedded returns string)
        """
        # First, temporarily replace $$ with a placeholder to protect escaped $
        ESCAPE_PLACEHOLDER = '\x00ESCAPED_DOLLAR\x00'
        value = value.replace('$$', ESCAPE_PLACEHOLDER)

        # Pattern to match $scope.path references (including array projection syntax like [*])
        pattern = r'\$([a-zA-Z_][a-zA-Z0-9_]*)\.([a-zA-Z0-9_.\[\]\*]+)'

        # Check if this is a pure reference (entire string is just $scope.path)
        match = re.fullmatch(pattern, value)
        if match:
            # Pure reference - return the actual value (can be any type)
            scope = match.group(1)
            path = match.group(2)
            return self._resolve_reference(scope, path, module_outputs)

        # Check if string contains any embedded references
        if '$' not in value:
            # No references, restore escaped $ and return
            return value.replace(ESCAPE_PLACEHOLDER, '$')

        # Embedded references - perform string interpolation
        def replace_reference(match):
            scope = match.group(1)
            path = match.group(2)
            resolved_value = self._resolve_reference(scope, path, module_outputs)
            # Convert to string for interpolation
            return str(resolved_value) if resolved_value is not None else ''

        # Replace all references in the string, then restore escaped $
        result = re.sub(pattern, replace_reference, value)
        return result.replace(ESCAPE_PLACEHOLDER, '$')

    def _resolve_reference(self, scope: str, path: str, module_outputs: Dict[str, Any]) -> Any:
        """
        Resolve a single reference based on scope and path

        Args:
            scope: Reference scope (state, module, step, config)
            path: Dot-separated path to navigate
            module_outputs: Module outputs dictionary

        Returns:
            Resolved value
        """
        if scope == 'state':
            return self._resolve_state(path)
        elif scope == 'module':
            return self._resolve_module(path, module_outputs)
        elif scope == 'step':
            return self._resolve_step(path)
        elif scope == 'config':
            return self._resolve_config(path)
        else:
            # Unknown scope
            return None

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

    def _resolve_config(self, path: Optional[str]) -> Any:
        """
        Resolve $config.key reference

        Args:
            path: Dot-separated path to navigate (e.g., 'keyword_history.max_selected_keywords')

        Returns:
            Value from config
        """
        if path is None:
            # $config with no path returns entire config
            return self.config

        # Navigate nested path
        return self._navigate_path(self.config, path)

    def _navigate_path(self, obj: Any, path: str) -> Any:
        """
        Navigate a dot-separated path through nested dictionaries/lists

        Supports array projection syntax: selected_options[*].label
        This will extract 'label' from each element in the 'selected_options' array

        Args:
            obj: Object to navigate
            path: Dot-separated path (e.g., 'user.address.city' or 'items[*].name')

        Returns:
            Value at path, or None if path doesn't exist
        """
        if path == '':
            return obj

        parts = path.split('.')
        current = obj

        for part in parts:
            # Check for numeric array indexing: field[0], field[1], etc.
            numeric_index_match = re.match(r'^([a-zA-Z_][a-zA-Z0-9_]*)\[(\d+)\]$', part)
            if numeric_index_match:
                field_name = numeric_index_match.group(1)
                index = int(numeric_index_match.group(2))

                # Navigate to the array field
                if isinstance(current, dict):
                    current = current.get(field_name)
                    if isinstance(current, list) and 0 <= index < len(current):
                        current = current[index]
                    else:
                        return None
                else:
                    return None
                continue

            # Check for array projection syntax: field[*]
            if '[*]' in part:
                # Extract field name before [*]
                field_name = part.replace('[*]', '')

                # Navigate to the array field
                if isinstance(current, dict) and field_name:
                    current = current.get(field_name)
                elif not field_name:
                    # Just [*] without field name - current is already the array
                    pass
                else:
                    return None

                # Mark that we need to project - continue processing with array
                if not isinstance(current, list):
                    return None
                # Array projection is handled - current remains the array
                # The next part in the path will be applied to each element
                continue

            # Check if we're in array projection mode (current is a list from previous [*])
            if isinstance(current, list):
                # Apply this part to each element in the array
                projected = []
                for item in current:
                    if isinstance(item, dict):
                        value = item.get(part)
                        if value is not None:
                            projected.append(value)
                    else:
                        # Can't navigate into non-dict items
                        pass
                current = projected
            elif isinstance(current, dict):
                current = current.get(part)
            else:
                return None

            if current is None:
                return None

        return current

    def _load_file_reference(self, ref_path: str, ref_type: str) -> Any:
        """
        Load content from an external file reference

        Args:
            ref_path: Path to the file (relative or absolute)
            ref_type: Type of content to load ("text" or "json")

        Returns:
            Loaded content (string for text, parsed object for json)

        Raises:
            ValueError: If ref_type is invalid
            FileNotFoundError: If file doesn't exist
            json.JSONDecodeError: If JSON parsing fails
        """
        # Build absolute path
        if not os.path.isabs(ref_path):
            full_path = os.path.normpath(os.path.join(self.base_dir, ref_path))
        else:
            full_path = os.path.normpath(ref_path)

        # Security: Ensure the path is within base_dir (prevent path traversal)
        if not os.path.isabs(ref_path):
            real_base = os.path.realpath(self.base_dir)
            real_path = os.path.realpath(full_path)
            if not real_path.startswith(real_base):
                raise ValueError(f"File reference '{ref_path}' points outside workflow directory")

        # Check cache (cache stores raw content, needs resolution for text)
        cache_key = (full_path, ref_type)
        if cache_key in self._file_cache:
            cached_content = self._file_cache[cache_key]
            # For text, resolve $state references (state may have changed)
            if ref_type == "text":
                return self._resolve_string(cached_content, {})
            return cached_content

        # Validate file exists
        if not os.path.exists(full_path):
            raise FileNotFoundError(f"Referenced file not found: {ref_path} (resolved to: {full_path})")

        # Load based on type
        if ref_type == "text":
            with open(full_path, 'r', encoding='utf-8') as f:
                raw_content = f.read()
            # Cache raw content, resolve $state references after cache lookup
            self._file_cache[cache_key] = raw_content
            # Resolve $state references within the loaded text
            return self._resolve_string(raw_content, {})
        elif ref_type == "json":
            with open(full_path, 'r', encoding='utf-8') as f:
                try:
                    content = json.load(f)
                except json.JSONDecodeError as e:
                    raise json.JSONDecodeError(
                        f"Invalid JSON in referenced file '{ref_path}': {e.msg}",
                        e.doc, e.pos
                    )
            # Cache and return
            self._file_cache[cache_key] = content
            return content
        else:
            raise ValueError(f"Invalid $ref type: '{ref_type}'. Must be 'text' or 'json'")
