"""
UX property extraction utilities for TUI.

Provides centralized access to UX configuration properties from schema objects.
Supports two formats (in priority order):
1. _ux object: { "_ux": { "display": "visible" } }
2. _ux.* flat: { "_ux.display": "visible", "_ux.card.title": "Hello" }

Flat notation supports nested paths:
- "_ux.display" -> { display: value }
- "_ux.card.title" -> { card: { title: value } }
"""

from typing import Any, Dict, List, Optional


def _set_nested_value(obj: Dict[str, Any], path: List[str], value: Any) -> None:
    """
    Set a nested value in a dictionary using a path list.
    Creates intermediate dictionaries as needed.

    Example:
        _set_nested_value({}, ["card", "title"], "Hello")
        # => { "card": { "title": "Hello" } }
    """
    current = obj
    for key in path[:-1]:
        if key not in current or not isinstance(current[key], dict):
            current[key] = {}
        current = current[key]
    current[path[-1]] = value


def get_ux(schema: Optional[Dict[str, Any]]) -> Dict[str, Any]:
    """
    Extract UX configuration from a schema object.

    Checks two locations in priority order:
    1. _ux object namespace: schema["_ux"]["key"]
    2. _ux.* flat notation: schema["_ux.key"] or schema["_ux.nested.key"]

    Flat notation values override _ux object values (allows selective overrides).

    Args:
        schema: Schema dictionary or None

    Returns:
        Dictionary with extracted UX properties

    Example:
        # Object notation:
        get_ux({ "_ux": { "display": "visible" } })
        # => { "display": "visible" }

        # Flat notation with nesting:
        get_ux({ "_ux.display": "visible", "_ux.card.title": "Hello" })
        # => { "display": "visible", "card": { "title": "Hello" } }

        # Mixed (flat overrides object):
        get_ux({ "_ux": { "display": "hidden" }, "_ux.display": "visible" })
        # => { "display": "visible" }
    """
    if not schema:
        return {}

    # Start with _ux object namespace (shallow copy)
    ux_object = schema.get("_ux", {})
    result: Dict[str, Any] = dict(ux_object) if isinstance(ux_object, dict) else {}

    # Apply _ux.* flat notation directly to result (overrides object values)
    for key in schema:
        if key.startswith("_ux."):
            path = key[4:].split(".")  # Remove "_ux." prefix and split by "."
            _set_nested_value(result, path, schema[key])

    return result


def get_ux_value(schema: Optional[Dict[str, Any]], key: str, default: Any = None) -> Any:
    """
    Get a single UX property value from a schema.

    Convenience function for getting one property without extracting all.
    Does not support nested paths - use get_ux() for nested access.

    Args:
        schema: Schema dictionary or None
        key: UX property key to retrieve (e.g., "display", "selectable")
        default: Default value if not found

    Returns:
        The property value or default
    """
    if not schema:
        return default

    ux_object = schema.get("_ux", {}) or {}

    # Priority 1: _ux object namespace
    if isinstance(ux_object, dict) and key in ux_object:
        return ux_object[key]

    # Priority 2: _ux.* flat notation
    flat_key = f"_ux.{key}"
    if flat_key in schema:
        return schema[flat_key]

    return default


def has_ux(schema: Optional[Dict[str, Any]]) -> bool:
    """
    Check if a UX configuration exists in the schema.

    Args:
        schema: Schema dictionary or None

    Returns:
        True if the schema has _ux object or _ux.* keys
    """
    if not schema:
        return False

    if schema.get("_ux"):
        return True

    for key in schema:
        if key.startswith("_ux."):
            return True

    return False
