"""
RefinementMixin - Unified refinement workflow module

Provides reusable refinement logic extracted from Steps 2, 3, 6:
- Interactive refinement selection
- Feedback collection
- History tracking
- API call with character limits
- Output updating

Extracted from common patterns in steps/step2.py, step3.py, step6.py
"""

from typing import Dict, Any, List, Optional, Callable
from datetime import datetime
from core.selection_helper import SelectionHelper
from core.display_formatter import DisplayFormatter
from core.prompt_engine import PromptEngine
from core.api_executor import APIExecutor


class RefinementMixin:
    """
    Provides reusable refinement workflow for steps.

    Typical usage pattern:
    1. Step calls refine_with_selection()
    2. User selects items to refine
    3. User provides feedback
    4. API called with refinement prompt
    5. Output updated with new values and history
    """

    def __init__(
        self,
        selection_helper: SelectionHelper,
        display_formatter: DisplayFormatter,
        prompt_engine: PromptEngine,
        api_executor: APIExecutor,
        logger: Any
    ):
        """
        Initialize refinement mixin.

        Args:
            selection_helper: SelectionHelper instance
            display_formatter: DisplayFormatter instance
            prompt_engine: PromptEngine instance
            api_executor: APIExecutor instance
            logger: Logger instance
        """
        self.selection = selection_helper
        self.display = display_formatter
        self.prompt_engine = prompt_engine
        self.api = api_executor
        self.logger = logger

    # Copied from workflow_processor.py:2357-2640 (Step 2 refinement pattern)
    # Copied from workflow_processor.py:2621-2757 (Step 3 refinement pattern)
    # Copied from workflow_processor.py:2813-2982 (Step 6 refinement pattern)
    def refine_with_selection(
        self,
        current_data: Dict[str, Any],
        refinement_history: List[Dict],
        available_keys: List[str],
        task_description: str,
        system_message: str = None,
        character_limits: Dict[str, int] = None,
        response_format: Dict = None,
        display_fn: Callable[[str, Any], None] = None,
        key_display_names: Dict[str, str] = None,
        allow_all: bool = True
    ) -> Optional[Dict[str, Any]]:
        """
        Interactive refinement workflow with key selection.

        Steps:
        1. Display current data
        2. User selects which keys to refine
        3. User provides feedback for each key
        4. Build refinement prompt with history
        5. Call API to generate refined content
        6. Return updated data with history entry

        Args:
            current_data: Current data dict {key: value}
            refinement_history: List of previous refinement iterations
            available_keys: List of keys that can be refined
            task_description: Description of what's being refined (e.g., "Image Generation Prompts")
            system_message: Optional system message for API call
            character_limits: Optional dict of {key: max_length}
            response_format: Optional JSON schema for API response
            display_fn: Optional function(key, value) to display current values
            key_display_names: Optional dict {key: display_name} for prettier prompts
            allow_all: If True, allow selecting 'all' keys

        Returns:
            Dict with updated data and new history entry, or None if cancelled
        """
        # Display current data
        self.display.print_header(f"CURRENT {task_description.upper()}")

        for key in available_keys:
            value = current_data.get(key, '')
            if display_fn:
                display_fn(key, value)
            else:
                char_count = len(value) if isinstance(value, str) else 0
                display_name = key_display_names.get(key, key) if key_display_names else key
                self.logger.info(f"\n{display_name} ({char_count} characters):")
                self.logger.info("─" * 80)
                self.logger.info(value)
                self.logger.info("")

        # Select keys to refine
        display_options = []
        for key in available_keys:
            display_name = key_display_names.get(key, key) if key_display_names else key
            display_options.append(display_name.replace('_', ' ').title())

        self.logger.info("\n" + "="*80)
        self.logger.info("SELECT ITEMS TO REFINE")
        self.logger.info("="*80 + "\n")

        for idx, display_name in enumerate(display_options, 1):
            self.logger.info(f"{idx}. {display_name}")

        # Get selection
        selected_indices = self.selection.select_indices_from_range(
            max_index=len(available_keys),
            prompt_text="Enter numbers of items to refine",
            allow_all=allow_all
        )

        if selected_indices is None:
            return None

        selected_keys = [available_keys[i] for i in selected_indices]

        # Collect feedback for each selected key
        refinement_requests = {}

        self.display.print_header("PROVIDE REFINEMENT FEEDBACK")
        self.logger.info("For each selected item, provide specific feedback on how to improve it.")
        self.logger.info("Press Enter on an empty line to finish each feedback.\n")

        for key in selected_keys:
            display_name = key_display_names.get(key, key) if key_display_names else key
            display_name_formatted = display_name.replace('_', ' ').title()

            self.logger.info(f"\n{'─'*80}")
            self.logger.info(f"Feedback for: {display_name_formatted}")
            self.logger.info('─'*80)

            feedback_lines = []
            self.logger.info("Enter feedback (empty line to finish):")
            while True:
                line = input()
                if line.strip() == '':
                    break
                feedback_lines.append(line)

            feedback = '\n'.join(feedback_lines)
            if feedback.strip():
                refinement_requests[key] = feedback.strip()

        if not refinement_requests:
            self.logger.warning("No feedback provided. Skipping refinement.")
            return None

        # Build refinement prompt
        self.logger.info("\n🤖 Generating refined content based on your feedback...")

        refinement_prompt = self.prompt_engine.build_refinement_prompt(
            current_data=current_data,
            refinement_requests=refinement_requests,
            refinement_history=refinement_history,
            task_description=task_description,
            character_limits=character_limits
        )

        # Call API
        try:
            response = self.api.execute(
                prompt=refinement_prompt,
                system_message=system_message,
                response_format=response_format
            )
        except Exception as e:
            self.logger.error(f"Failed to refine: {e}")
            return None

        # Extract refined data from response
        # Response format depends on the schema, but typically:
        # - Simple: {key1: value1, key2: value2}
        # - Nested: {prompts: {key1: value1, key2: value2}}

        refined_data = response
        if 'prompts' in response and isinstance(response['prompts'], dict):
            # Nested format
            refined_data = response['prompts']

        # Update current_data with refined values
        updated_data = current_data.copy()
        for key in selected_keys:
            if key in refined_data:
                updated_data[key] = refined_data[key]

        # Create history entry
        history_entry = {
            'timestamp': datetime.now().isoformat(),
            'iteration': len(refinement_history) + 1,
            'refined_keys': selected_keys,
            'refinement_requests': refinement_requests,
            'previous_values': {k: current_data.get(k, '') for k in selected_keys},
            'new_values': {k: updated_data.get(k, '') for k in selected_keys}
        }

        # Return updated data with history
        return {
            'data': updated_data,
            'history_entry': history_entry
        }

    # Copied from workflow_processor.py:2813-2982 (Step 6 dual refinement pattern)
    def refine_with_full_feedback(
        self,
        current_data: Dict[str, Any],
        refinement_history: List[Dict],
        task_description: str,
        feedback_prompt: str,
        system_message: str = None,
        character_limits: Dict[str, int] = None,
        response_format: Dict = None
    ) -> Optional[Dict[str, Any]]:
        """
        Refinement workflow with single feedback for all fields.

        Used when refining multiple related fields together (e.g., Step 6 music prompts).

        Args:
            current_data: Current data dict
            refinement_history: List of previous refinement iterations
            task_description: Description of what's being refined
            feedback_prompt: Prompt text for feedback collection
            system_message: Optional system message for API call
            character_limits: Optional dict of {key: max_length}
            response_format: Optional JSON schema for API response

        Returns:
            Dict with updated data and new history entry, or None if cancelled
        """
        # Display current data
        self.display.print_header(f"CURRENT {task_description.upper()}")

        for key, value in current_data.items():
            char_count = len(value) if isinstance(value, str) else 0
            display_name = key.replace('_', ' ').title()
            self.logger.info(f"\n{display_name} ({char_count} characters):")
            self.logger.info("─" * 80)
            self.logger.info(value)
            self.logger.info("")

        # Collect feedback
        self.display.print_header("PROVIDE REFINEMENT FEEDBACK")
        self.logger.info(feedback_prompt)
        self.logger.info("Press Enter on an empty line to finish.\n")

        feedback_lines = []
        while True:
            line = input()
            if line.strip() == '':
                break
            feedback_lines.append(line)

        feedback = '\n'.join(feedback_lines).strip()

        if not feedback:
            self.logger.warning("No feedback provided. Skipping refinement.")
            return None

        # Build refinement prompt
        self.logger.info("\n🤖 Generating refined content based on your feedback...")

        # Build refinement requests dict with feedback for all keys
        refinement_requests = {key: feedback for key in current_data.keys()}

        refinement_prompt = self.prompt_engine.build_refinement_prompt(
            current_data=current_data,
            refinement_requests=refinement_requests,
            refinement_history=refinement_history,
            task_description=task_description,
            character_limits=character_limits
        )

        # Call API
        try:
            response = self.api.execute(
                prompt=refinement_prompt,
                system_message=system_message,
                response_format=response_format
            )
        except Exception as e:
            self.logger.error(f"Failed to refine: {e}")
            return None

        # Extract refined data
        refined_data = response
        if 'prompts' in response and isinstance(response['prompts'], dict):
            refined_data = response['prompts']

        # Create history entry
        history_entry = {
            'timestamp': datetime.now().isoformat(),
            'iteration': len(refinement_history) + 1,
            'feedback': feedback,
            'previous_values': current_data.copy(),
            'new_values': refined_data.copy()
        }

        return {
            'data': refined_data,
            'history_entry': history_entry
        }

    @staticmethod
    def add_history_entry(
        step_output: Dict,
        history_entry: Dict,
        history_key: str = 'refinement_history'
    ) -> None:
        """
        Add history entry to step output in place.

        Args:
            step_output: Step output dict to modify
            history_entry: History entry to add
            history_key: Key for history list (default: 'refinement_history')
        """
        if history_key not in step_output:
            step_output[history_key] = []
        step_output[history_key].append(history_entry)

    @staticmethod
    def get_refinement_history(
        step_output: Dict,
        history_key: str = 'refinement_history'
    ) -> List[Dict]:
        """
        Get refinement history from step output.

        Args:
            step_output: Step output dict
            history_key: Key for history list (default: 'refinement_history')

        Returns:
            List of history entries (empty list if none)
        """
        return step_output.get(history_key, [])
