"""
Template Validator for Jinja2 Templates

Validates Jinja2 templates against available context before rendering.
Provides detailed error messages when templates reference missing variables.

This module is shared between server and TUI components.

Part of Phase 1: Graceful Template Fallback
See: architecture/2025_12_17_workflow_state_validation_proposal.md
"""

import re
import logging
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

_logger = logging.getLogger(__name__)


@dataclass
class TemplateValidationResult:
    """Result of template validation."""
    valid: bool
    missing_variables: List[str] = field(default_factory=list)
    error: Optional[str] = None
    location: str = "unknown"

    def get_error_message(self) -> str:
        """Get a human-readable error message."""
        if self.error:
            return f"Template parse error: {self.error}"
        if self.missing_variables:
            return f"Missing: {', '.join(self.missing_variables)}"
        return ""


class TemplateValidator:
    """
    Validates Jinja2 templates against available context.

    Provides pre-render validation to catch missing variables before
    the template is rendered, giving helpful error messages instead
    of silent failures.

    Used by:
    - TUI: mixins.py for display_format rendering
    - Server: jinja2_resolver.py for module input resolution
    """

    def validate_template(
        self,
        template: str,
        context: Dict[str, Any],
        location: str = "unknown"
    ) -> TemplateValidationResult:
        """
        Check if template can be rendered with given context.

        Args:
            template: Jinja2 template string
            context: Dictionary of variables available for rendering
            location: Optional location identifier for error messages

        Returns:
            TemplateValidationResult with validation status and any issues
        """
        from jinja2 import Environment, meta

        env = Environment()

        try:
            ast = env.parse(template)
            referenced = meta.find_undeclared_variables(ast)
        except Exception as e:
            return TemplateValidationResult(
                valid=False,
                error=str(e),
                location=location
            )

        missing = []

        for var in referenced:
            if var not in context:
                missing.append(var)
            elif var == 'state':
                # Check deep state references like state.foo.bar
                state_refs = self._extract_state_refs(template)
                state_obj = context.get('state', {})
                for ref in state_refs:
                    if not self._resolve_path(state_obj, ref):
                        missing.append(f"state.{ref}")

        return TemplateValidationResult(
            valid=len(missing) == 0,
            missing_variables=missing,
            location=location
        )

    def extract_state_refs(self, template: str) -> List[str]:
        """
        Extract state.* references from template.

        Examples:
            '{{ state.selected_core_aesthetic.art_style_prefix }}'
                -> ['selected_core_aesthetic']
            '{{ state.foo }} and {{ state.bar.baz }}'
                -> ['foo', 'bar']

        Returns top-level state keys only.
        """
        pattern = r'\{\{[^}]*state\.([a-zA-Z_][a-zA-Z0-9_]*)'
        matches = re.findall(pattern, template)
        return list(set(matches))

    def _extract_state_refs(self, template: str) -> List[str]:
        """
        Extract full state references like 'foo.bar.baz' from template.

        Returns the full path after 'state.' for validation.
        """
        pattern = r'state\.([a-zA-Z_][a-zA-Z0-9_.]*)'
        matches = re.findall(pattern, template)
        return list(set(matches))

    def _resolve_path(self, obj: Any, path: str) -> bool:
        """
        Check if path exists in object.

        Args:
            obj: Object to check (typically state dict)
            path: Dot-separated path like 'foo.bar.baz'

        Returns:
            True if path can be resolved, False otherwise
        """
        parts = path.split('.')
        current = obj

        for part in parts:
            if isinstance(current, dict) and part in current:
                current = current[part]
            elif hasattr(current, part):
                current = getattr(current, part)
            else:
                return False
        return True

    def log_missing_refs(
        self,
        template: str,
        context: Dict[str, Any],
        location: str = "unknown"
    ) -> List[str]:
        """
        Log warnings for missing state references.

        Args:
            template: Jinja2 template string
            context: Dictionary of available context
            location: Location identifier for log messages

        Returns:
            List of missing state key names
        """
        state_refs = self.extract_state_refs(template)
        state_obj = context.get('state', {})
        missing = []

        for ref in state_refs:
            if ref not in state_obj:
                missing.append(ref)
                _logger.warning(
                    f"[TemplateValidator] Template at {location} references "
                    f"missing state key: 'state.{ref}'"
                )

        return missing
