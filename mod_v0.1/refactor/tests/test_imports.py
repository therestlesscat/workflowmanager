"""
Import tests - ensures all modules can be imported without errors.

This test would have caught the import typo in step3.py.
"""

import pytest


class TestImports:
    """Test that all modules can be imported."""

    def test_import_core_modules(self):
        """Test importing all core modules."""
        from core.prompt_engine import PromptEngine
        from core.api_executor import APIExecutor
        from core.selection_helper import SelectionHelper
        from core.display_formatter import DisplayFormatter
        from core.refinement_mixin import RefinementMixin

        assert PromptEngine is not None
        assert APIExecutor is not None
        assert SelectionHelper is not None
        assert DisplayFormatter is not None
        assert RefinementMixin is not None

    def test_import_api_modules(self):
        """Test importing API provider modules."""
        from api.base_provider import BaseAIProvider
        from api.openai_provider import OpenAIProvider
        from api.claude_provider import ClaudeProvider

        assert BaseAIProvider is not None
        assert OpenAIProvider is not None
        assert ClaudeProvider is not None

    def test_import_utils_modules(self):
        """Test importing utility modules."""
        from utils.logging_utils import setup_logging, ConditionalFormatter
        from utils.json_utils import parse_json_response, encode_image_to_base64
        from utils.input_utils import start_keyboard_listener, get_multiline_input

        assert setup_logging is not None
        assert ConditionalFormatter is not None
        assert parse_json_response is not None
        assert encode_image_to_base64 is not None
        assert start_keyboard_listener is not None
        assert get_multiline_input is not None

    def test_import_step_modules(self):
        """Test importing all step modules."""
        from steps.base_step import BaseStep
        from steps.step1 import Step1
        from steps.step2 import Step2
        from steps.step3 import Step3
        from steps.step4 import Step4
        from steps.step5 import Step5
        from steps.step6 import Step6
        from steps.step7 import Step7
        from steps.step8 import Step8

        assert BaseStep is not None
        assert Step1 is not None
        assert Step2 is not None
        assert Step3 is not None
        assert Step4 is not None
        assert Step5 is not None
        assert Step6 is not None
        assert Step7 is not None
        assert Step8 is not None

    def test_import_orchestrator(self):
        """Test importing workflow orchestrator."""
        from workflow_orchestrator import WorkflowOrchestrator

        assert WorkflowOrchestrator is not None

    def test_import_main(self):
        """Test that main.py can be imported."""
        import main

        assert main is not None

    def test_steps_init_imports(self):
        """Test that steps package correctly exports all steps."""
        from steps import (
            Step1, Step2, Step3, Step4,
            Step5, Step6, Step7, Step8
        )

        assert Step1 is not None
        assert Step2 is not None
        assert Step3 is not None
        assert Step4 is not None
        assert Step5 is not None
        assert Step6 is not None
        assert Step7 is not None
        assert Step8 is not None
