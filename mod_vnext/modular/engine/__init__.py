"""
Modular Workflow Engine

Core engine for executing JSON-defined workflows with pluggable modules.
"""

from .module_interface import Module, ModuleInput, ModuleOutput, ModuleExecutionError
from .module_registry import ModuleRegistry
from .state_manager import StateManager
from .parameter_resolver import ParameterResolver

__all__ = [
    'Module',
    'ModuleInput',
    'ModuleOutput',
    'ModuleExecutionError',
    'ModuleRegistry',
    'StateManager',
    'ParameterResolver',
]
