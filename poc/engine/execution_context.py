"""
Execution Context - Provides modules with access to workflow services
"""

import logging
from typing import Dict, Any, Optional
from .state_manager import StateManager
from .parameter_resolver import ParameterResolver


class ExecutionContext:
    """
    Context object passed to modules during execution.

    Provides access to:
    - Logger for output
    - State manager for reading/writing state
    - Parameter resolver for resolving references
    - Services (AI providers, etc.)
    - Configuration
    """

    def __init__(
        self,
        state_manager: StateManager,
        parameter_resolver: ParameterResolver,
        logger: Optional[logging.Logger] = None,
        services: Optional[Dict[str, Any]] = None,
        config: Optional[Dict[str, Any]] = None
    ):
        """
        Initialize execution context

        Args:
            state_manager: StateManager instance
            parameter_resolver: ParameterResolver instance
            logger: Logger instance (creates default if None)
            services: Dictionary of named services
            config: Workflow configuration
        """
        self.state = state_manager
        self.resolver = parameter_resolver
        self.logger = logger or self._create_default_logger()
        self.services = services or {}
        self.config = config or {}

    def _create_default_logger(self) -> logging.Logger:
        """Create default logger if none provided"""
        logger = logging.getLogger('workflow')
        if not logger.handlers:
            handler = logging.StreamHandler()
            formatter = logging.Formatter('%(levelname)-8s %(message)s')
            handler.setFormatter(formatter)
            logger.addHandler(handler)
            logger.setLevel(logging.INFO)
        return logger

    def get_service(self, name: str) -> Any:
        """
        Get a named service

        Args:
            name: Service name (e.g., 'ai_provider')

        Returns:
            Service object

        Raises:
            KeyError: If service not found
        """
        if name not in self.services:
            raise KeyError(f"Service '{name}' not found in context")
        return self.services[name]

    def has_service(self, name: str) -> bool:
        """
        Check if service exists

        Args:
            name: Service name

        Returns:
            True if service exists
        """
        return name in self.services

    def get_config(self, key: str, default: Any = None) -> Any:
        """
        Get configuration value

        Args:
            key: Configuration key
            default: Default value if key doesn't exist

        Returns:
            Configuration value
        """
        return self.config.get(key, default)
