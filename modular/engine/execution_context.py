"""
Execution Context - Provides modules with access to workflow services
"""

import logging
from typing import Dict, Any, Optional
from .state_manager import StateManager
from .parameter_resolver import ParameterResolver


class NoInfoPrefixFormatter(logging.Formatter):
    """Custom formatter for TUI mode - no prefixes since router methods add them"""

    def format(self, record):
        # In TUI mode, router.write_debug/warning/error already add prefixes
        # So formatter should just return the message as-is
        return record.getMessage()


class ColoredConsoleFormatter(logging.Formatter):
    """Custom formatter for console mode with colors and no duplicate prefixes"""

    # ANSI color codes
    COLORS = {
        'DEBUG': '\033[36m',      # Cyan
        'INFO': '',               # No color
        'WARNING': '\033[33m',    # Yellow
        'ERROR': '\033[31m',      # Red
        'CRITICAL': '\033[1;31m', # Bold Red
        'RESET': '\033[0m'        # Reset
    }

    def format(self, record):
        # Check if this record has no_prefix extra attribute
        if hasattr(record, 'no_prefix') and record.no_prefix:
            return record.getMessage()

        # Get the color for this level
        color = self.COLORS.get(record.levelname, '')
        reset = self.COLORS['RESET'] if color else ''

        # For INFO level, don't show prefix or color
        if record.levelno == logging.INFO:
            return record.getMessage()

        # For other levels, add colored prefix
        return f"{color}{record.levelname:<8s}{reset} {record.getMessage()}"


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
        self.services = services or {}
        self.config = config or {}

        # Get router reference first (before creating logger)
        # Check which mode to use (priority: pt > rich > tui > console)
        use_pt = self.services.get('use_pt', False)
        use_rich = self.services.get('use_rich', False)
        use_tui = self.services.get('use_tui', False)

        if use_pt:
            # prompt_toolkit mode - get PromptToolkitRouter
            try:
                from engine.prompt_toolkit_router import get_prompt_toolkit_router
                self.router = get_prompt_toolkit_router()
            except Exception:
                self.router = None
        elif use_rich:
            # Rich mode - get RichRouter
            try:
                from engine.rich_router import get_rich_router
                self.router = get_rich_router()
            except Exception:
                self.router = None
        elif use_tui:
            # Textual TUI mode - get TextualRouter
            try:
                from engine.textual_router import get_textual_router
                self.router = get_textual_router()
            except Exception:
                self.router = None
        else:
            # Console mode - get ConsoleRouter
            try:
                from engine.console_router import get_console_router
                self.router = get_console_router()
            except Exception:
                self.router = None

        # Create logger after router is set
        self.logger = logger or self._create_default_logger()

    def _create_default_logger(self) -> logging.Logger:
        """Create default logger if none provided"""
        logger = logging.getLogger('workflow')

        # Always set the level based on verbose flag
        verbose = self.services.get('verbose', False)
        logger.setLevel(logging.DEBUG if verbose else logging.INFO)

        # Only add handlers if they don't exist
        if not logger.handlers:
            # Try to use the router from context if available
            router = None
            if self.router:
                router = self.router
            else:
                # Try TextualRouter
                try:
                    from engine.textual_router import get_textual_router
                    router = get_textual_router()
                except:
                    pass

            if router:
                # Create custom handler that routes to the router
                class RouterLoggingHandler(logging.Handler):
                    def __init__(self, router):
                        super().__init__()
                        self.router = router

                    def emit(self, record):
                        try:
                            msg = self.format(record)
                            if record.levelno >= logging.ERROR:
                                self.router.write_error(msg)
                            elif record.levelno >= logging.WARNING:
                                self.router.write_warning(msg)
                            elif record.levelno >= logging.INFO:
                                self.router.write_info(msg)
                            else:
                                # DEBUG level
                                self.router.write_debug(msg)
                        except:
                            pass

                handler = RouterLoggingHandler(router)
                # Use colored formatter for console mode, regular for TUI/Rich/PT modes
                use_pt = self.services.get('use_pt', False)
                use_rich = self.services.get('use_rich', False)
                use_tui = self.services.get('use_tui', False)
                if use_pt or use_rich or use_tui:
                    formatter = NoInfoPrefixFormatter()
                else:
                    formatter = ColoredConsoleFormatter()
                handler.setFormatter(formatter)
                logger.addHandler(handler)
            else:
                # Fallback to standard StreamHandler
                handler = logging.StreamHandler()
                formatter = ColoredConsoleFormatter()
                handler.setFormatter(formatter)
                logger.addHandler(handler)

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
