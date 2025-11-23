"""
Retry Manager - Handles module retry logic with parameter modification and history tracking
"""

from typing import Dict, Any, List, Optional, Tuple
import json


class RetryManager:
    """
    Manages retry logic for modules with modifiable parameters.

    Tracks full history of all attempts including:
    - All parameter values for each attempt
    - Results/outputs from each attempt
    - User modifications for each retry
    """

    def __init__(self, context):
        """
        Initialize retry manager

        Args:
            context: ExecutionContext instance
        """
        self.context = context
        self.history = {}  # module_instance_id -> attempt history

    def should_retry(self, module_id: str, retry_config: Dict[str, Any],
                     attempt_number: int, outputs: Dict[str, Any]) -> Tuple[bool, Optional[Dict[str, Any]]]:
        """
        Ask user if they want to retry and collect parameter modifications.

        Args:
            module_id: Module identifier
            retry_config: Retry configuration from workflow
            attempt_number: Current attempt number (1-based)
            outputs: Outputs from the module execution

        Returns:
            Tuple of (should_retry: bool, modified_params: Dict or None)
        """
        modifiable_params = retry_config.get('modifiable_params', [])
        max_retries = retry_config.get('max_retries', None)  # None = unlimited

        # Check if we have hit max retries (if specified)
        if max_retries is not None and attempt_number >= max_retries:
            self.context.logger.warning(f"Maximum retries ({max_retries}) reached")
            return False, None

        # Show current attempt info
        self.context.logger.info("")
        self.context.logger.info("=" * 80)
        self.context.logger.info(f"Attempt #{attempt_number} completed")

        # Show history if this is not the first attempt
        if attempt_number > 1:
            self._display_history(module_id, modifiable_params)

        self.context.logger.info("")
        self.context.logger.info("Options:")
        self.context.logger.info("  1. Accept and continue")
        self.context.logger.info("  2. Retry with modifications")
        self.context.logger.info("")

        # Get user choice
        while True:
            try:
                choice = input("Select option (1-2): ").strip()
                if choice in ['1', '2']:
                    break
                self.context.logger.warning("Please enter 1 or 2")
            except (EOFError, KeyboardInterrupt):
                return False, None

        if choice == '1':
            return False, None

        # User wants to retry - collect parameter modifications
        self.context.logger.info("")
        self.context.logger.info("=" * 80)
        self.context.logger.info("Select parameters to modify:")
        self.context.logger.info("")

        for i, param in enumerate(modifiable_params, 1):
            self.context.logger.info(f"  {i}. {param}")
        self.context.logger.info(f"  {len(modifiable_params) + 1}. Done (proceed with retry)")
        self.context.logger.info("")

        modified_params = {}

        while True:
            try:
                selection = input(f"Select parameter to modify (1-{len(modifiable_params) + 1}): ").strip()

                if selection == str(len(modifiable_params) + 1):
                    # Done selecting
                    break

                try:
                    param_idx = int(selection) - 1
                    if 0 <= param_idx < len(modifiable_params):
                        param_name = modifiable_params[param_idx]

                        # Get current value from history
                        current_value = self._get_current_value(module_id, param_name)

                        self.context.logger.info(f"Current value for '{param_name}': {current_value}")
                        new_value = input(f"Enter new value: ").strip()

                        # Try to parse as number or keep as string
                        try:
                            if '.' in new_value:
                                new_value = float(new_value)
                            else:
                                new_value = int(new_value)
                        except ValueError:
                            pass  # Keep as string

                        modified_params[param_name] = new_value
                        self.context.logger.info(f"Set {param_name} = {new_value}")
                        self.context.logger.info("")
                    else:
                        self.context.logger.warning("Invalid selection")
                except ValueError:
                    self.context.logger.warning("Please enter a number")
            except (EOFError, KeyboardInterrupt):
                return False, None

        if not modified_params:
            self.context.logger.warning("No parameters modified, using same values")

        return True, modified_params

    def record_attempt(self, module_id: str, attempt_number: int,
                      params: Dict[str, Any], outputs: Dict[str, Any]):
        """
        Record an attempt in history.

        Args:
            module_id: Module identifier
            attempt_number: Attempt number (1-based)
            params: Parameters used for this attempt
            outputs: Outputs from this attempt
        """
        if module_id not in self.history:
            self.history[module_id] = []

        self.history[module_id].append({
            'attempt': attempt_number,
            'params': params.copy(),
            'outputs': outputs.copy()
        })

    def get_history(self, module_id: str, param_names: Optional[List[str]] = None) -> List[Dict[str, Any]]:
        """
        Get history for a module, optionally filtered to specific parameters.

        Args:
            module_id: Module identifier
            param_names: Optional list of parameter names to include

        Returns:
            List of attempt records
        """
        if module_id not in self.history:
            return []

        history = self.history[module_id]

        if param_names is None:
            return history

        # Filter to only requested parameters
        filtered = []
        for attempt in history:
            filtered_attempt = {
                'attempt': attempt['attempt'],
                'params': {k: v for k, v in attempt['params'].items() if k in param_names}
            }
            filtered.append(filtered_attempt)

        return filtered

    def get_history_for_template(self, module_id: str, param_names: List[str]) -> str:
        """
        Format history for use in prompt templates.

        Args:
            module_id: Module identifier
            param_names: Parameters to include in history

        Returns:
            Formatted string of history
        """
        history = self.get_history(module_id, param_names)

        if not history:
            return "No previous attempts"

        lines = []
        for attempt in history:
            lines.append(f"Attempt #{attempt['attempt']}:")
            for param, value in attempt['params'].items():
                # Truncate long values
                value_str = str(value)
                if len(value_str) > 100:
                    value_str = value_str[:100] + "..."
                lines.append(f"  {param}: {value_str}")

        return "\n".join(lines)

    def _display_history(self, module_id: str, param_names: List[str]):
        """Display history of previous attempts"""
        self.context.logger.info("")
        self.context.logger.info("Previous attempts:")
        self.context.logger.info("-" * 80)

        history_str = self.get_history_for_template(module_id, param_names)
        for line in history_str.split('\n'):
            self.context.logger.info(line)

        self.context.logger.info("-" * 80)

    def _get_current_value(self, module_id: str, param_name: str) -> Any:
        """Get current value of a parameter from history"""
        if module_id not in self.history or not self.history[module_id]:
            return None

        last_attempt = self.history[module_id][-1]
        return last_attempt['params'].get(param_name, None)
