"""
Selection Helper - Unified selection UI module

Handles all user selection patterns:
- List selection (single/multiple)
- Number input validation
- Comma/space separated input parsing
- Yes/no prompts

Extracted from common patterns in Steps 1, 2, 3, 4, 5, 6.
"""

from typing import List, Optional, Callable, Any


class SelectionHelper:
    """Provides reusable selection UI patterns."""

    def __init__(self, logger: Any):
        """
        Initialize selection helper.

        Args:
            logger: Logger instance for output
        """
        self.logger = logger

    def select_single_from_list(
        self,
        items: List[Any],
        prompt_text: str = "Enter number",
        display_fn: Callable[[Any, int], str] = None,
        header: str = None
    ) -> Optional[Any]:
        """
        Select a single item from a list.

        Args:
            items: List of items to choose from
            prompt_text: Prompt text for input
            display_fn: Optional function(item, index) -> display_string
            header: Optional header to display

        Returns:
            Selected item or None if cancelled
        """
        if not items:
            self.logger.error("No items available for selection")
            return None

        # Display header
        if header:
            self.logger.info(f"\n{'='*80}")
            self.logger.info(header)
            self.logger.info(f"{'='*80}\n")

        # Display items
        for idx, item in enumerate(items, 1):
            if display_fn:
                display_text = display_fn(item, idx)
            else:
                display_text = str(item)
            self.logger.info(f"{idx}. {display_text}")

        # Get selection
        while True:
            try:
                selection = input(f"\n{prompt_text} (1-{len(items)}), or 'c' to cancel: ").strip().lower()

                if selection == 'c':
                    return None

                idx = int(selection)
                if 1 <= idx <= len(items):
                    return items[idx - 1]
                else:
                    self.logger.error(f"Please enter a number between 1 and {len(items)}")
            except ValueError:
                self.logger.error("Please enter a valid number")

    def select_multiple_from_list(
        self,
        items: List[Any],
        prompt_text: str = "Enter numbers",
        display_fn: Callable[[Any, int], str] = None,
        header: str = None,
        allow_all: bool = True
    ) -> Optional[List[Any]]:
        """
        Select multiple items from a list.

        Args:
            items: List of items to choose from
            prompt_text: Prompt text for input
            display_fn: Optional function(item, index) -> display_string
            header: Optional header to display
            allow_all: If True, allow 'all' to select everything

        Returns:
            List of selected items or None if cancelled
        """
        if not items:
            self.logger.error("No items available for selection")
            return None

        # Display header
        if header:
            self.logger.info(f"\n{'='*80}")
            self.logger.info(header)
            self.logger.info(f"{'='*80}\n")

        # Display items
        for idx, item in enumerate(items, 1):
            if display_fn:
                display_text = display_fn(item, idx)
            else:
                display_text = str(item)
            self.logger.info(f"{idx}. {display_text}")

        # Get selection
        all_option = "'all', " if allow_all else ""
        while True:
            selection_input = input(
                f"\n{prompt_text} (e.g., '1,2,3' or '1 2 3'{', ' + all_option if allow_all else ''}or 'c' to cancel): "
            ).strip().lower()

            if selection_input == 'c':
                return None

            if allow_all and selection_input == 'all':
                return items.copy()

            try:
                # Parse comma or space separated
                if ',' in selection_input:
                    parts = selection_input.split(',')
                else:
                    parts = selection_input.split()

                indices = [int(x.strip()) for x in parts]

                # Validate all indices
                if all(1 <= idx <= len(items) for idx in indices):
                    return [items[idx - 1] for idx in indices]
                else:
                    self.logger.error(f"All numbers must be between 1 and {len(items)}")
            except ValueError:
                self.logger.error("Invalid input. Please enter numbers separated by commas or spaces")

    def select_indices_from_range(
        self,
        max_index: int,
        prompt_text: str = "Enter numbers",
        allow_all: bool = True
    ) -> Optional[List[int]]:
        """
        Select indices from a range.

        Simpler version that just returns indices rather than items.

        Args:
            max_index: Maximum index value
            prompt_text: Prompt text for input
            allow_all: If True, allow 'all' to select everything

        Returns:
            List of selected indices (0-based) or None if cancelled
        """
        all_option = "'all', " if allow_all else ""
        while True:
            selection_input = input(
                f"\n{prompt_text} (1-{max_index}{', ' + all_option if allow_all else ''}, or 'c' to cancel): "
            ).strip().lower()

            if selection_input == 'c':
                return None

            if allow_all and selection_input == 'all':
                return list(range(max_index))

            try:
                # Parse comma or space separated
                if ',' in selection_input:
                    parts = selection_input.split(',')
                else:
                    parts = selection_input.split()

                indices = [int(x.strip()) for x in parts]

                # Validate and convert to 0-based
                if all(1 <= idx <= max_index for idx in indices):
                    return [idx - 1 for idx in indices]
                else:
                    self.logger.error(f"All numbers must be between 1 and {max_index}")
            except ValueError:
                self.logger.error("Invalid input. Please enter numbers separated by commas or spaces")

    def get_number_input(
        self,
        prompt_text: str,
        min_value: int = None,
        max_value: int = None
    ) -> Optional[int]:
        """
        Get a number input from user with validation.

        Args:
            prompt_text: Prompt text
            min_value: Optional minimum value
            max_value: Optional maximum value

        Returns:
            Number or None if cancelled
        """
        range_text = ""
        if min_value is not None and max_value is not None:
            range_text = f" ({min_value}-{max_value})"
        elif min_value is not None:
            range_text = f" (min: {min_value})"
        elif max_value is not None:
            range_text = f" (max: {max_value})"

        while True:
            try:
                value = input(f"\n{prompt_text}{range_text}, or 'c' to cancel: ").strip().lower()

                if value == 'c':
                    return None

                num = int(value)

                # Validate range
                if min_value is not None and num < min_value:
                    self.logger.error(f"Value must be at least {min_value}")
                    continue
                if max_value is not None and num > max_value:
                    self.logger.error(f"Value must be at most {max_value}")
                    continue

                return num

            except ValueError:
                self.logger.error("Please enter a valid number")

    def confirm_action(self, prompt_text: str, default_yes: bool = False) -> bool:
        """
        Ask for yes/no confirmation.

        Args:
            prompt_text: Question to ask
            default_yes: If True, default to yes on empty input

        Returns:
            True if yes, False if no
        """
        default_hint = " [Y/n]" if default_yes else " [y/N]"
        while True:
            response = input(f"\n{prompt_text}{default_hint}: ").strip().lower()

            if response == '':
                return default_yes
            elif response in ['y', 'yes']:
                return True
            elif response in ['n', 'no']:
                return False
            else:
                self.logger.error("Please enter 'y' or 'n'")
