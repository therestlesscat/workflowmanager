"""
Jinja2 Parameter Resolver - Resolves parameter references using Jinja2 templating

Uses Jinja2's native {{ state.key }} syntax for all parameter references.
Supports complex expressions including array indexing with dynamic indices.

Part of Phase 1: Graceful Template Fallback - logs warnings for missing state keys.
See: architecture/2025_12_17_workflow_state_validation_proposal.md
"""

import os
import json
import logging
from typing import Dict, Any
from jinja2 import Environment, BaseLoader, TemplateSyntaxError, UndefinedError, Undefined
from shared.template_validator import TemplateValidator

_logger = logging.getLogger(__name__)


class SilentUndefined(Undefined):
    """Custom undefined that returns None instead of raising errors."""
    def _fail_with_undefined_error(self, *args, **kwargs):
        return None

    def __str__(self):
        return ''

    def __iter__(self):
        return iter([])

    def __bool__(self):
        return False

    def __getattr__(self, name):
        return SilentUndefined()

    def __getitem__(self, key):
        return SilentUndefined()


class Jinja2Resolver:
    """
    Resolves parameter references using Jinja2 templating.

    Supports the following reference formats:
    - {{ state.key }}           - Get from workflow state
    - {{ module.output_name }}  - Get from previous module output
    - {{ step.key }}            - Get from current step configuration
    - {{ config.key }}          - Get from workflow config
    - {{ state.array[state.index] }} - Dynamic array indexing

    File references:
    - {"$ref": "path", "type": "text"}   - Load text file
    - {"$ref": "path", "type": "json"}   - Load and parse JSON file
    - {"$ref": "path", "type": "jinja2"} - Load and render Jinja2 template
    """

    def __init__(self, state_manager, base_dir: str = '.', config: Dict[str, Any] = None):
        """
        Initialize Jinja2 resolver.

        Args:
            state_manager: StateManager/StateProxy instance for state access
            base_dir: Base directory for resolving file references
            config: Workflow configuration dictionary
        """
        self.state = state_manager
        self.base_dir = base_dir
        self.config = config or {}
        self._file_cache = {}

        # Template validator for logging warnings about missing state keys
        self._validator = TemplateValidator()

        # Create Jinja2 environment
        # Note: trim_blocks and lstrip_blocks are False to preserve newlines in templates
        self._env = Environment(
            loader=BaseLoader(),
            autoescape=False,
            undefined=SilentUndefined,
            trim_blocks=False,
            lstrip_blocks=False
        )

    def resolve(self, value: Any, module_outputs: Dict[str, Any] = None) -> Any:
        """
        Recursively resolve parameter references.

        Args:
            value: Value to resolve (can be string, dict, list, or primitive)
            module_outputs: Dictionary of outputs from previous modules in current step

        Returns:
            Resolved value with all references replaced
        """
        if module_outputs is None:
            module_outputs = {}

        # Check for $ref pattern first
        if isinstance(value, dict) and '$ref' in value:
            return self._handle_ref(value, module_outputs)

        if isinstance(value, str):
            return self._resolve_string(value, module_outputs)
        elif isinstance(value, dict):
            return {k: self.resolve(v, module_outputs) for k, v in value.items()}
        elif isinstance(value, list):
            return [self.resolve(item, module_outputs) for item in value]
        else:
            # Primitive types pass through
            return value

    def _resolve_string(self, value: str, module_outputs: Dict[str, Any], location: str = "unknown") -> Any:
        """
        Resolve a string with Jinja2 expressions.

        Handles:
        1. Pure Jinja2 expression: "{{ state.key }}" -> returns actual value (any type)
        2. Mixed content: "Hello {{ state.name }}!" -> interpolated string
        """
        # Check if string contains any Jinja2 expressions
        if '{{' not in value and '{%' not in value:
            return value

        # Build template context
        context = self._build_context(module_outputs)

        # Log warnings for missing state references (Phase 1: Graceful Template Fallback)
        self._validator.log_missing_refs(value, context, location)

        # Check if this is a pure expression (just {{ expr }})
        stripped = value.strip()
        if stripped.startswith('{{') and stripped.endswith('}}'):
            inner = stripped[2:-2]
            # Ensure it's a single expression (no nested {{ }})
            if '{{' not in inner and '}}' not in inner:
                # Pure expression - return the actual value, not string
                return self._eval_expression(inner.strip(), context)

        # Mixed content or complex template - render as string
        try:
            template = self._env.from_string(value)
            return template.render(**context)
        except TemplateSyntaxError as e:
            raise ValueError(f"Jinja2 syntax error: {e.message}")
        except UndefinedError as e:
            raise ValueError(f"Jinja2 undefined variable: {e.message}")

    def _eval_expression(self, expr: str, context: Dict[str, Any]) -> Any:
        """
        Evaluate a simple expression to get its actual value (not stringified).

        This allows {{ state.items[0] }} to return the actual dict/list,
        not just a string representation.
        """
        import logging
        logger = logging.getLogger(__name__)
        try:
            compiled = self._env.compile_expression(expr)
            result = compiled(**context)
            # Debug logging for aesthetic_selections
            if 'aesthetic_selections' in expr:
                logger.info(f"[EVAL_EXPR] expr='{expr}', result type={type(result).__name__}")
                if isinstance(result, list) and len(result) > 0:
                    first = result[0]
                    logger.info(f"[EVAL_EXPR] First item type={type(first).__name__}")
                    if isinstance(first, dict):
                        logger.info(f"[EVAL_EXPR] First item keys={list(first.keys())}")
                        logger.info(f"[EVAL_EXPR] First item data={first}")
            return result
        except Exception:
            # Fallback to string rendering
            template = self._env.from_string('{{ ' + expr + ' }}')
            return template.render(**context)

    def _build_context(self, module_outputs: Dict[str, Any]) -> Dict[str, Any]:
        """Build the Jinja2 template context."""
        import logging
        logger = logging.getLogger(__name__)

        state_dict = self.state.get_all_state() if hasattr(self.state, 'get_all_state') else dict(self.state)

        # Debug: check if aesthetic_selections is in state
        if 'aesthetic_selections' in state_dict:
            selections = state_dict['aesthetic_selections']
            logger.info(f"[BUILD_CONTEXT] aesthetic_selections in state: type={type(selections).__name__}, len={len(selections) if isinstance(selections, list) else 'N/A'}")
            if isinstance(selections, list) and len(selections) > 0:
                first = selections[0]
                logger.info(f"[BUILD_CONTEXT] First selection: type={type(first).__name__}, data={first}")

        return {
            'state': state_dict,
            'module': module_outputs,
            'step': self.state.get_step_config() if hasattr(self.state, 'get_step_config') else {},
            'config': self.config
        }

    def _handle_ref(self, ref_config: Dict[str, Any], module_outputs: Dict[str, Any]) -> Any:
        """Handle $ref file references."""
        ref_path = ref_config['$ref']
        ref_type = ref_config.get('type', 'text')

        # Debug logging
        import logging
        logger = logging.getLogger(__name__)
        full_path = self._resolve_path(ref_path) if isinstance(ref_path, str) else 'N/A'
        logger.debug(f"[REF] Loading $ref: path='{ref_path}', type='{ref_type}', base_dir='{self.base_dir}', resolved='{full_path}'")

        if not isinstance(ref_path, str):
            raise ValueError(f"$ref value must be a string, got {type(ref_path).__name__}")
        if ref_type not in ('text', 'json', 'template', 'jinja2', 'raw'):
            raise ValueError(f"$ref type must be 'text', 'json', 'template', 'jinja2', or 'raw', got '{ref_type}'")

        if ref_type == 'jinja2':
            return self._load_jinja2_template(ref_path, ref_config, module_outputs)
        elif ref_type == 'template':
            return self._load_template(ref_path, ref_config, module_outputs)
        else:
            return self._load_file(ref_path, ref_type, module_outputs)

    def _load_file(self, ref_path: str, ref_type: str, module_outputs: Dict[str, Any]) -> Any:
        """Load content from file."""
        full_path = self._resolve_path(ref_path)

        import logging
        logger = logging.getLogger(__name__)
        logger.info(f"[LOAD_FILE] Loading: {ref_path} -> {full_path} (exists: {os.path.exists(full_path)})")

        if not os.path.exists(full_path):
            raise FileNotFoundError(f"Referenced file not found: {ref_path} (resolved to: {full_path})")

        cache_key = (full_path, ref_type)
        if cache_key in self._file_cache:
            content = self._file_cache[cache_key]
            if ref_type == 'text':
                # Re-resolve in case state changed
                return self._resolve_string(content, module_outputs)
            return content

        with open(full_path, 'r', encoding='utf-8') as f:
            raw_content = f.read()

        if ref_type == 'json':
            try:
                content = json.load(open(full_path, 'r', encoding='utf-8'))
            except json.JSONDecodeError as e:
                raise json.JSONDecodeError(f"Invalid JSON in '{ref_path}': {e.msg}", e.doc, e.pos)
            self._file_cache[cache_key] = content
            return content
        elif ref_type == 'raw':
            # Return raw content without any Jinja2 processing
            # Use this when the content is a template that should be processed later
            self._file_cache[cache_key] = raw_content
            return raw_content
        else:
            self._file_cache[cache_key] = raw_content
            return self._resolve_string(raw_content, module_outputs)

    def _load_jinja2_template(self, ref_path: str, ref_config: Dict[str, Any], module_outputs: Dict[str, Any]) -> str:
        """Load and render a Jinja2 template file."""
        full_path = self._resolve_path(ref_path)

        if not os.path.exists(full_path):
            raise FileNotFoundError(f"Jinja2 template not found: {ref_path} (resolved to: {full_path})")

        with open(full_path, 'r', encoding='utf-8') as f:
            template_content = f.read()

        # Build context with automatic state/step/config access
        context = self._build_context(module_outputs)

        # Merge any extra template_data
        template_data = ref_config.get('template_data')
        if template_data:
            resolved_data = self.resolve(template_data, module_outputs)
            context.update(resolved_data)

        # Log warnings for missing state references (Phase 1: Graceful Template Fallback)
        self._validator.log_missing_refs(template_content, context, f"template:{ref_path}")

        try:
            template = self._env.from_string(template_content)
            return template.render(**context)
        except TemplateSyntaxError as e:
            raise ValueError(f"Jinja2 syntax error in '{ref_path}' line {e.lineno}: {e.message}")
        except UndefinedError as e:
            raise ValueError(f"Jinja2 undefined variable in '{ref_path}': {e.message}")

    def _load_template(self, ref_path: str, ref_config: Dict[str, Any], module_outputs: Dict[str, Any]) -> str:
        """Load and process a simple {{var}} template file."""
        import re

        full_path = self._resolve_path(ref_path)

        if not os.path.exists(full_path):
            raise FileNotFoundError(f"Template file not found: {ref_path} (resolved to: {full_path})")

        with open(full_path, 'r', encoding='utf-8') as f:
            template_content = f.read()

        # Resolve template_data
        template_data = ref_config.get('template_data', {})
        resolved_data = self.resolve(template_data, module_outputs)

        # Simple {{variable}} substitution
        def replace_var(match):
            var_name = match.group(1)
            value = resolved_data.get(var_name, '')
            if isinstance(value, (dict, list)):
                return json.dumps(value, indent=2)
            return str(value) if value else ''

        return re.sub(r'\{\{(\w+)\}\}', replace_var, template_content)

    def _resolve_path(self, ref_path: str) -> str:
        """Resolve a file path relative to base_dir."""
        if os.path.isabs(ref_path):
            return os.path.normpath(ref_path)

        full_path = os.path.normpath(os.path.join(self.base_dir, ref_path))

        # Security check for path traversal
        real_base = os.path.realpath(self.base_dir)
        real_path = os.path.realpath(full_path)
        if not real_path.startswith(real_base):
            raise ValueError(f"File reference '{ref_path}' points outside workflow directory")

        return full_path


# Alias for backwards compatibility with imports
ParameterResolver = Jinja2Resolver
