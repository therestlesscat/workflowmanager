"""
Media Providers Package

This package contains media generation provider implementations. Each provider
lives in its own subfolder with:
- provider.py: The provider implementation

Providers are auto-registered when imported via the @register decorator.
"""

# Import providers to trigger registration
from .midapi.provider import MidAPIProvider
from .leonardo.provider import LeonardoProvider

__all__ = ['MidAPIProvider', 'LeonardoProvider']
