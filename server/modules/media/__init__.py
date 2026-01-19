"""
Media Providers Package

This package contains media generation provider implementations and the
media.generate module. Each provider lives in its own subfolder with:
- provider.py: The provider implementation

Providers are auto-registered when imported via the @register decorator.
"""

# Import providers to trigger registration
from .midapi.provider import MidAPIProvider
from .leonardo.provider import LeonardoProvider

# Module
from .generate import MediaGenerateModule

# Sub-action handler (events are in models.sub_action)
from .sub_action import (
    execute_media_sub_action,
    MediaSubActionRequest,
)

__all__ = [
    # Module
    'MediaGenerateModule',
    # Providers
    'MidAPIProvider',
    'LeonardoProvider',
    # Sub-action
    'execute_media_sub_action',
    'MediaSubActionRequest',
]
