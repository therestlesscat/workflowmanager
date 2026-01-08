"""
Unified Validation Contract - JSON Schema 2020-12 validation wrapper.

Provides consistent validation interface for use across:
- Server modules (io.validate, user.form)
- TUI (if needed)

Uses jsonschema library with Draft202012Validator for JSON Schema 2020-12 compliance.
WebUI uses Ajv library with same draft for client-side validation parity.

See: issues/2026_01_08_unified_validation/r3.md for design details.
"""

from dataclasses import dataclass, field
from typing import Any, List, Optional
from jsonschema import Draft202012Validator
from jsonschema.exceptions import SchemaError


@dataclass
class ValidationError:
    """
    Normalized validation error format.

    Matches the TypeScript interface in webui/src/lib/validation.ts
    to ensure consistent error handling across client and server.
    """
    path: str              # JSON pointer to invalid field (e.g., "/items/0/count")
    message: str           # Human-readable error message
    keyword: str           # Schema keyword that failed (e.g., "minimum", "required")
    schema_path: str = ""  # Path in schema where error occurred


@dataclass
class ValidationResult:
    """Result of schema validation."""
    valid: bool
    errors: List[ValidationError] = field(default_factory=list)


def validate_against_schema(
    data: Any,
    schema: dict,
    *,
    check_schema: bool = True
) -> ValidationResult:
    """
    Validate data against a JSON Schema 2020-12.

    Args:
        data: The data to validate (can be any JSON-compatible type)
        schema: JSON Schema 2020-12 compliant schema
        check_schema: Whether to validate the schema itself first (default: True)

    Returns:
        ValidationResult with valid=True/False and list of errors

    Raises:
        SchemaError: If check_schema=True and the schema itself is invalid

    Example:
        schema = {
            "type": "object",
            "properties": {
                "count": {"type": "integer", "minimum": 0}
            },
            "required": ["count"]
        }

        result = validate_against_schema({"count": -1}, schema)
        # result.valid = False
        # result.errors = [ValidationError(path="/count", message="-1 is less than...", keyword="minimum")]
    """
    # Validate schema first if requested
    if check_schema:
        Draft202012Validator.check_schema(schema)

    validator = Draft202012Validator(schema)
    errors: List[ValidationError] = []

    for error in validator.iter_errors(data):
        # Build JSON pointer path
        path_parts = [str(p) for p in error.absolute_path]
        path = "/" + "/".join(path_parts) if path_parts else ""

        # Build schema path
        schema_path_parts = [str(p) for p in error.schema_path]
        schema_path = "/" + "/".join(schema_path_parts) if schema_path_parts else ""

        errors.append(ValidationError(
            path=path,
            message=error.message,
            keyword=error.validator,
            schema_path=schema_path
        ))

    return ValidationResult(
        valid=len(errors) == 0,
        errors=errors
    )


def format_errors_for_display(errors: List[ValidationError]) -> List[str]:
    """
    Format validation errors as human-readable strings.

    Args:
        errors: List of ValidationError objects

    Returns:
        List of formatted error strings like "path: message"
    """
    result = []
    for err in errors:
        if err.path:
            result.append(f"{err.path}: {err.message}")
        else:
            result.append(err.message)
    return result


def validate_schema(schema: dict) -> Optional[str]:
    """
    Check if a schema itself is valid JSON Schema 2020-12.

    Args:
        schema: The schema to validate

    Returns:
        None if valid, error message string if invalid
    """
    try:
        Draft202012Validator.check_schema(schema)
        return None
    except SchemaError as e:
        return str(e.message)
