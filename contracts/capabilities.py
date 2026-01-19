"""
Client Capabilities Contract.

Defines the supported capabilities that clients can declare and workflows can require.
Capabilities correspond to user.* modules that require client interaction.

Both server and clients import from here to ensure consistency.
"""

from typing import List, Set

# =============================================================================
# Supported Capabilities
# =============================================================================

# All capabilities supported by the system
# Each corresponds to a module that requires client interaction
SUPPORTED_CAPABILITIES: Set[str] = {
    "user.text_input",      # Text input (single or multi-line)
    "user.select",          # Structured selection from options
    "user.form",            # Table-style form input with schema
    "user.pause",           # Pause/continue with message display
    "user.file_input",      # File upload/selection
    "media.generate",       # Media generation and selection (images/videos)
}


# =============================================================================
# Client Capability Profiles
# =============================================================================

# WebUI capabilities - supports all interaction types
WEBUI_CAPABILITIES: List[str] = [
    "user.text_input",
    "user.select",
    "user.form",
    "user.pause",
    "user.file_input",
    "media.generate",
]

# TUI capabilities - text-based interactions only
TUI_CAPABILITIES: List[str] = [
    "user.text_input",
    "user.select",
    "user.pause",
    "user.file_input",
]


# =============================================================================
# Validation Helpers
# =============================================================================

def validate_capabilities(capabilities: List[str]) -> List[str]:
    """
    Validate a list of capabilities against supported set.

    Args:
        capabilities: List of capability strings from client

    Returns:
        List of invalid capabilities (empty if all valid)
    """
    return [cap for cap in capabilities if cap not in SUPPORTED_CAPABILITIES]


def validate_workflow_requires(requires: List[dict]) -> List[str]:
    """
    Validate requires list from a workflow execution_group.

    Args:
        requires: List of {"capability": str, "priority": int} dicts

    Returns:
        List of invalid capability names (empty if all valid)
    """
    invalid = []
    for req in requires:
        cap = req.get("capability")
        if cap and cap not in SUPPORTED_CAPABILITIES:
            invalid.append(cap)
    return invalid
