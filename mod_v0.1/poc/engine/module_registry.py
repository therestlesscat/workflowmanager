"""
Module Registry - Discovers and manages workflow modules
"""

from typing import Dict, Optional
from .module_interface import Module


class ModuleRegistry:
    """
    Registry for workflow modules.

    Modules can be registered manually or discovered automatically.
    Provides lookup by module ID (e.g., 'user.text_input', 'api.call').
    """

    def __init__(self):
        """Initialize empty registry"""
        self._modules: Dict[str, Module] = {}

    def register(self, module: Module) -> None:
        """
        Register a module

        Args:
            module: Module instance to register

        Raises:
            ValueError: If module ID already registered
        """
        module_id = module.module_id
        if module_id in self._modules:
            raise ValueError(f"Module '{module_id}' is already registered")

        self._modules[module_id] = module

    def get_module(self, module_id: str) -> Module:
        """
        Get module by ID

        Args:
            module_id: Module identifier (e.g., 'user.text_input')

        Returns:
            Module instance

        Raises:
            KeyError: If module not found
        """
        if module_id not in self._modules:
            raise KeyError(f"Module '{module_id}' not found in registry")

        return self._modules[module_id]

    def has_module(self, module_id: str) -> bool:
        """
        Check if module exists

        Args:
            module_id: Module identifier

        Returns:
            True if module is registered
        """
        return module_id in self._modules

    def list_modules(self) -> list:
        """
        Get list of all registered module IDs

        Returns:
            List of module IDs
        """
        return list(self._modules.keys())

    def unregister(self, module_id: str) -> None:
        """
        Unregister a module

        Args:
            module_id: Module identifier

        Raises:
            KeyError: If module not found
        """
        if module_id not in self._modules:
            raise KeyError(f"Module '{module_id}' not found in registry")

        del self._modules[module_id]

    def clear(self) -> None:
        """Clear all registered modules"""
        self._modules.clear()
