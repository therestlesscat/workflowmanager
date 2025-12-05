"""
Parameter Resolver - Resolves parameter references like $state.key, $module.output
"""

import re
import os
import json
from typing import Dict, Any, Optional
from jinja2 import Environment, BaseLoader, TemplateSyntaxError, UndefinedError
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
    - {"$ref": "path", "type": "jinja2", "template_data": {...}} - Jinja2 template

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
            if ref_type not in ('text', 'json', 'template', 'jinja2'):
                raise ValueError(f"$ref type must be 'text', 'json', 'template', or 'jinja2', got '{ref_type}'")

            # Handle template types specially
            if ref_type == 'template':
                return self._load_template_reference(ref_path, value, module_outputs)
            if ref_type == 'jinja2':
                return self._load_jinja2_template(ref_path, value, module_outputs)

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
        # Also handles nested $state references inside brackets like [$state.index[0]]
        pattern = r'\$([a-zA-Z_][a-zA-Z0-9_]*)\.([a-zA-Z0-9_.\[\]\*\$]+)'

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
        Resolve $step.key reference for current step configuration

        Accesses the current step's configuration (model_groups, default_groups, etc.)
        set via state.set_step_config(step)

        Args:
            path: Path within step config (e.g., 'model_groups', 'default_groups')

        Returns:
            Value from current step configuration
        """
        if path is None:
            # $step with no path returns entire step config
            return self.state.get_step_config()

        # Navigate directly into current step config
        step_config = self.state.get_step_config()
        return self._navigate_path(step_config, path)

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

        Supports dynamic index references: data[$state.selected_indices[0]]
        This will resolve the index from state before accessing the array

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
            # Check for dynamic index reference: field[$state.path] or field[$config.path]
            # Use a more permissive pattern that handles nested brackets like [$state.arr[0]]
            dynamic_index_match = re.match(r'^([a-zA-Z_][a-zA-Z0-9_]*)\[\$([a-zA-Z_]+)\.(.+)\]$', part)
            if dynamic_index_match:
                field_name = dynamic_index_match.group(1)
                index_scope = dynamic_index_match.group(2)
                index_path = dynamic_index_match.group(3)

                # Remove trailing ] that might have been captured if there were nested brackets
                # Count brackets to find the correct end
                bracket_count = 0
                actual_end = len(index_path)
                for i, char in enumerate(index_path):
                    if char == '[':
                        bracket_count += 1
                    elif char == ']':
                        if bracket_count == 0:
                            actual_end = i
                            break
                        bracket_count -= 1
                index_path = index_path[:actual_end]

                # Resolve the dynamic index
                dynamic_index = self._resolve_reference(index_scope, index_path, {})

                # Navigate to the array/object field
                if isinstance(current, dict) and field_name:
                    current = current.get(field_name)
                elif not field_name:
                    # No field name, current is the container
                    pass
                else:
                    return None

                # Access by resolved index
                if isinstance(current, list) and isinstance(dynamic_index, int):
                    if 0 <= dynamic_index < len(current):
                        current = current[dynamic_index]
                    else:
                        return None
                elif isinstance(current, dict) and isinstance(dynamic_index, str):
                    current = current.get(dynamic_index)
                else:
                    return None
                continue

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
            raise ValueError(f"Invalid $ref type: '{ref_type}'. Must be 'text', 'json', or 'template'")

    def _load_template_reference(self, ref_path: str, ref_config: Dict[str, Any],
                                   module_outputs: Dict[str, Any]) -> str:
        """
        Load and process a template file with variable substitution.

        Template files use {{variable_name}} syntax for placeholders.
        Variables are provided in ref_config['template_data'].

        Args:
            ref_path: Path to the template file
            ref_config: Full $ref config including template_data
            module_outputs: Module outputs for resolving state references

        Returns:
            Processed template string with all variables substituted
        """
        import re

        # Build absolute path
        if not os.path.isabs(ref_path):
            full_path = os.path.normpath(os.path.join(self.base_dir, ref_path))
        else:
            full_path = os.path.normpath(ref_path)

        # Load template file
        if not os.path.exists(full_path):
            raise FileNotFoundError(f"Template file not found: {ref_path} (resolved to: {full_path})")

        with open(full_path, 'r', encoding='utf-8') as f:
            template_content = f.read()

        # Get and resolve template_data
        template_data = ref_config.get('template_data', {})
        resolved_data = self.resolve(template_data, module_outputs)

        # Generic {{variable}} substitution
        def replace_var(match):
            var_name = match.group(1)
            value = resolved_data.get(var_name, '')
            if isinstance(value, (dict, list)):
                return json.dumps(value, indent=2)
            return str(value) if value else ''

        result = re.sub(r'\{\{(\w+)\}\}', replace_var, template_content)
        return result

    def _load_jinja2_template(self, ref_path: str, ref_config: Dict[str, Any],
                               module_outputs: Dict[str, Any]) -> str:
        """
        Load and process a Jinja2 template file.

        Automatically provides access to:
        - state: Full workflow state dict
        - step: Current step configuration dict
        - config: Workflow configuration dict

        Templates can access these directly:
        - {{ state.tone_selection[0].label }}
        - {{ step.model_groups.sora.label }}
        - {{ config.keyword_history.max_selected_keywords }}

        Supports full Jinja2 syntax including:
        - Variable access: {{ state.field }}
        - Loops: {% for item in state.items %}...{% endfor %}
        - Conditionals: {% if state.flag %}...{% endif %}
        - Filters: {{ value | default('') }}
        - Set variables: {% set concept = state.concepts[state.index] %}

        Args:
            ref_path: Path to the template file
            ref_config: Full $ref config (template_data is optional, merged with auto-context)
            module_outputs: Module outputs for resolving state references

        Returns:
            Rendered template string
        """
        # Build absolute path
        if not os.path.isabs(ref_path):
            full_path = os.path.normpath(os.path.join(self.base_dir, ref_path))
        else:
            full_path = os.path.normpath(ref_path)

        # Load template file
        if not os.path.exists(full_path):
            raise FileNotFoundError(f"Jinja2 template not found: {ref_path} (resolved to: {full_path})")

        with open(full_path, 'r', encoding='utf-8') as f:
            template_content = f.read()

        # Build template context with automatic state/step/config access
        template_context = {
            'state': self.state.get_all_state(),
            'step': self.state.get_step_config() or {},
            'config': self.config or {}
        }

        # If template_data is provided, resolve it and merge (for backwards compat or extra vars)
        template_data = ref_config.get('template_data')
        if template_data:
            resolved_data = self.resolve(template_data, module_outputs)
            template_context.update(resolved_data)

        # Create Jinja2 environment
        env = Environment(
            loader=BaseLoader(),
            autoescape=False,  # Don't escape - we're generating prompts, not HTML
            trim_blocks=True,
            lstrip_blocks=True
        )

        try:
            template = env.from_string(template_content)
            result = template.render(**template_context)
            return result
        except TemplateSyntaxError as e:
            raise ValueError(f"Jinja2 syntax error in '{ref_path}' line {e.lineno}: {e.message}")
        except UndefinedError as e:
            raise ValueError(f"Jinja2 undefined variable in '{ref_path}': {e.message}")
