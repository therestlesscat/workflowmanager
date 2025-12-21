"""
Jinja2 Parameter Resolver - Resolves Jinja2 expressions at runtime.

Uses Jinja2's native {{ state.key }} syntax for all parameter references.
Supports complex expressions including array indexing with dynamic indices.

NOTE: This resolver handles ONLY Jinja2 expressions ({{ }} syntax).
$ref resolution is handled at upload time by WorkflowResolver.

Part of Phase 1: Graceful Template Fallback - logs warnings for missing state keys.
See: architecture/2025_12_17_workflow_state_validation_proposal.md
"""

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
    Resolves Jinja2 expressions at runtime.

    Supports the following reference formats:
    - {{ state.key }}           - Get from workflow state
    - {{ module.output_name }}  - Get from previous module output
    - {{ step.key }}            - Get from current step configuration
    - {{ config.key }}          - Get from workflow config
    - {{ state.array[state.index] }} - Dynamic array indexing

    NOTE: $ref resolution is handled at upload time by WorkflowResolver.
    This resolver only handles {{ }} Jinja2 expressions at runtime.
    """

    def __init__(
        self,
        state_manager,
        config: Dict[str, Any] = None
    ):
        """
        Initialize Jinja2 resolver.

        Args:
            state_manager: StateManager/StateProxy instance for state access
            config: Workflow configuration dictionary
        """
        self.state = state_manager
        self.config = config or {}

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
        Recursively resolve Jinja2 expressions in parameter values.

        Args:
            value: Value to resolve (can be string, dict, list, or primitive)
            module_outputs: Dictionary of outputs from previous modules in current step

        Returns:
            Resolved value with all Jinja2 expressions evaluated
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
        try:
            compiled = self._env.compile_expression(expr)
            return compiled(**context)
        except Exception:
            # Fallback to string rendering
            template = self._env.from_string('{{ ' + expr + ' }}')
            return template.render(**context)

    def _build_context(self, module_outputs: Dict[str, Any]) -> Dict[str, Any]:
        """Build the Jinja2 template context."""
        state_dict = self.state.get_all_state() if hasattr(self.state, 'get_all_state') else dict(self.state)

        return {
            'state': state_dict,
            'module': module_outputs,
            'step': self.state.get_step_config() if hasattr(self.state, 'get_step_config') else {},
            'config': self.config
        }



# Alias for backwards compatibility with imports
ParameterResolver = Jinja2Resolver
