"""
Core initialization and setup for WorkflowProcessor.

Contains: __init__, _setup_logging, _load_ai_provider, _create_provider_with_config, _load_workflow
NO LOGIC CHANGES - exact copy of original code
"""

import argparse
import json
import os
import logging
from typing import Dict, List, Optional, Any
from datetime import datetime
import sys
import re
from pathlib import Path
import base64
import shutil

# Import from split files
from helpers import ValidationRerunRequested, ConditionalFormatter, timer_worker
from ai_providers import AIProvider, OpenAIProvider, ClaudeProvider

class WorkflowProcessorBase:
    """Base class with core initialization."""

    def __init__(self, workflow_path: str, project_folder: str, verbose: bool = False, ask_for_refinement: bool = False, ai_config_path: str = "ai_config.json"):
        self.workflow_path = workflow_path
        self.project_folder = project_folder
        self.ws_folder = os.path.join(project_folder, "ws")  # Workspace folder for workflow files
        self.ask_for_refinement = ask_for_refinement
        self.logger = self._setup_logging(verbose)

        # Load AI provider configuration
        self.ai_provider = self._load_ai_provider(ai_config_path)
        self.logger.info(f"Using AI Provider: {self.ai_provider.get_provider_name()} ({self.ai_provider.config.get('model')})")

        self.workflow = self._load_workflow()
        self.user_inputs = {}
        self.step_outputs_cache = {}  # Cache for loaded step outputs


    def _setup_logging(self, verbose: bool) -> logging.Logger:
        """Configure colored logging."""
        log_level = logging.DEBUG if verbose else logging.INFO

        # Use custom formatter that conditionally shows log level
        # Verbose mode: always show level prefix
        # Non-verbose mode: show prefix only for WARNING and above
        fmt = "%(log_color)s%(levelname)-8s%(reset)s %(message)s" if verbose else "%(log_color)s%(message)s%(reset)s"
        formatter = ConditionalFormatter(
            fmt,
            log_colors={
                'DEBUG': 'cyan',
                'INFO': 'green',
                'WARNING': 'yellow',
                'ERROR': 'red',
                'CRITICAL': 'red,bg_white'
            },
            verbose=verbose
        )

        logger = logging.getLogger("workflow")
        logger.setLevel(log_level)

        # Remove existing handlers
        logger.handlers = []

        # Add new handler with our formatter
        handler = logging.StreamHandler()
        handler.setFormatter(formatter)
        logger.addHandler(handler)

        return logger



    def _load_ai_provider(self, ai_config_path: str) -> AIProvider:
        """Load AI provider configuration and instantiate the provider."""
        try:
            with open(ai_config_path, 'r', encoding='utf-8') as f:
                ai_config = json.load(f)
        except FileNotFoundError:
            self.logger.error(f"AI config file not found: {ai_config_path}")
            self.logger.error("Please create an ai_config.json file with your AI provider settings.")
            raise
        except json.JSONDecodeError:
            self.logger.error(f"Invalid JSON in AI config file: {ai_config_path}")
            raise

        provider_name = ai_config.get('provider', '').lower()

        if provider_name == 'openai':
            return OpenAIProvider(ai_config, self.logger)
        elif provider_name == 'claude':
            return ClaudeProvider(ai_config, self.logger)
        else:
            self.logger.error(f"Unknown AI provider: {provider_name}")
            self.logger.error("Supported providers: 'openai', 'claude'")
            raise ValueError(f"Unknown AI provider: {provider_name}")


    def _create_provider_with_config(self, execution: Dict) -> AIProvider:
        """Create an AI provider with merged config from execution and base config.

        Args:
            execution: Execution dict that may contain 'ai_config' with provider/model/other settings

        Returns:
            AIProvider instance with merged configuration
        """
        # Start with base config
        merged_config = self.ai_provider.config.copy()

        # Override with execution-specific ai_config if present
        execution_ai_config = execution.get('ai_config', {})
        if execution_ai_config:
            merged_config.update(execution_ai_config)
            self.logger.debug(f"Merged ai_config from execution: {execution_ai_config}")

        # Create provider based on merged config
        provider_name = merged_config.get('provider', '').lower()

        if provider_name == 'openai':
            return OpenAIProvider(merged_config, self.logger)
        elif provider_name == 'claude':
            return ClaudeProvider(merged_config, self.logger)
        else:
            # Fallback to default provider
            return self.ai_provider


    def _load_workflow(self) -> Dict:
        """Load and validate the workflow template."""
        try:
            with open(self.workflow_path, 'r', encoding='utf-8') as f:
                return json.load(f)
        except json.JSONDecodeError:
            self.logger.error(f"Invalid JSON in workflow file: {self.workflow_path}")
            raise
        except FileNotFoundError:
            self.logger.error(f"Workflow file not found: {self.workflow_path}")
            raise


