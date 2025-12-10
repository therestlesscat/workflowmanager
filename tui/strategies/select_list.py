"""
SelectFromListStrategy - Handles selection from a list of options.
"""

from typing import List
from contracts import InteractionRequest, InteractionResponse
from .base import InteractionStrategy
from .mixins import ColorMixin, RetryableMixin
from ..colors import Colors


class SelectFromListStrategy(InteractionStrategy, ColorMixin, RetryableMixin):
    """Strategy for handling select from list interactions."""

    def handle(self, request: InteractionRequest) -> InteractionResponse:
        """Handle selection from list interaction."""
        try:
            # Check display settings from request
            display_data = request.display_data or {}
            show_compatibility = display_data.get('show_compatibility', False)
            track_usage = display_data.get('track_usage', False)
            display_before = display_data.get('display_before')

            # Render display_before content if present
            if display_before:
                self.handler._render_display_before(display_before)

            # Display prompt and title
            if request.title:
                self._log(f"\n{request.title}")
            if request.prompt:
                self._log(request.prompt)

            # Display options with colors based on metadata
            for i, opt in enumerate(request.options, 1):
                metadata = opt.metadata or {}

                # Determine color based on compatibility or usage
                color = Colors.RESET
                suffix = ""

                # Compatibility coloring (takes precedence for color)
                if show_compatibility and 'compatibility' in metadata:
                    compat = metadata['compatibility']
                    color = compat.get('color', Colors.RESET)
                    score = compat.get('score', 0)
                    suffix = f" [{int(score)}%]"

                # Usage time - can be shown alongside compatibility
                if track_usage and 'usage' in metadata:
                    usage = metadata['usage']
                    time_ago = usage.get('time_ago', '')
                    last_used = usage.get('last_used', '')

                    # Get time-based color only if no compatibility color
                    if not (show_compatibility and 'compatibility' in metadata) and last_used:
                        color = self._get_time_based_color(last_used)
                    if time_ago:
                        suffix += f" (last: {time_ago})"

                # Build display line based on display_type
                display_type = metadata.get('display_type', '')
                paragraph = metadata.get('paragraph', {})
                sentences = paragraph.get('sentences', [])
                color_combo = metadata.get('color_combo', {})

                if display_type == 'paragraph' and sentences:
                    self._log(f"  {color}{i}. {opt.label}{suffix}{Colors.RESET}")
                    for idx, sentence in enumerate(sentences, 1):
                        self._log(f"     {Colors.DIM}[{idx}]{Colors.RESET} {sentence}")
                    self._log("")
                elif display_type == 'color_combo' and color_combo:
                    self._render_color_combo(i, opt, suffix, color, color_combo)
                elif opt.description:
                    self._log(f"  {color}{i}. {opt.label} - {opt.description}{suffix}{Colors.RESET}")
                else:
                    self._log(f"  {color}{i}. {opt.label}{suffix}{Colors.RESET}")

            # Get retryable config and display options
            retryable = display_data.get('retryable')
            shortcut_map = {}
            number_map = {}

            if retryable:
                self._log("")
                shortcut_map, numbered_options = self._display_retryable_options(retryable)
                number_map = self._display_retryable_numbered_options(
                    numbered_options,
                    len(request.options) + 1
                )

            total_options = len(request.options)
            is_multi = request.max_selections > 1

            # Build input prompt
            if is_multi:
                input_prompt = f"Select option(s) (1-{total_options}, space or comma-separated): "
            elif request.default_selection is not None:
                input_prompt = f"Select option (1-{total_options}) [{request.default_selection + 1}]: "
            else:
                input_prompt = f"Select option (1-{total_options}): "

            while True:
                user_input = self._prompt(input_prompt)

                # Check retryable options first
                if retryable:
                    retryable_response = self._handle_retryable_input(
                        user_input, retryable, shortcut_map, number_map,
                        request.interaction_id
                    )
                    if retryable_response:
                        return retryable_response

                # Handle default selection for Enter key
                if not user_input and request.default_selection is not None and not is_multi:
                    idx = request.default_selection
                    if 0 <= idx < len(request.options):
                        opt = request.options[idx]
                        return InteractionResponse(
                            interaction_id=request.interaction_id,
                            selected_indices=[idx],
                            selected_options=[{"id": opt.id, "label": opt.label, "metadata": opt.metadata}],
                            value=opt.label
                        )

                if not user_input:
                    self._log_warning("Please select an option.")
                    continue

                # Parse selection(s)
                try:
                    if is_multi:
                        selected_indices = self._parse_multi_selection(user_input, total_options)
                        if not selected_indices:
                            self._log_warning("No valid selections. Please try again.")
                            continue
                    else:
                        idx = int(user_input) - 1
                        if idx < 0 or idx >= total_options:
                            self._log_warning(f"Selection is out of range (1-{total_options}).")
                            continue
                        selected_indices = [idx]

                    # Process selected indices
                    selected_options = []
                    final_indices = []

                    for idx in selected_indices:
                        if idx < len(request.options):
                            opt = request.options[idx]
                            final_indices.append(idx)
                            selected_options.append({
                                "id": opt.id,
                                "label": opt.label,
                                "description": opt.description,
                                "metadata": opt.metadata
                            })

                    if final_indices:
                        value = selected_options[0]["label"] if len(selected_options) == 1 else ", ".join(o["label"] for o in selected_options)
                        return InteractionResponse(
                            interaction_id=request.interaction_id,
                            selected_indices=final_indices,
                            selected_options=selected_options,
                            value=value
                        )

                except ValueError:
                    self._log_warning("Invalid input. Please enter a number.")

        except (KeyboardInterrupt, EOFError):
            return InteractionResponse(
                interaction_id=request.interaction_id,
                cancelled=True
            )

    def _render_color_combo(self, i: int, opt, suffix: str, color: str, color_combo: dict):
        """Render color combination display with swatches."""
        font_name = color_combo.get('font_name', 'Unknown')
        text_color = color_combo.get('text_color', '')
        stroke_color = color_combo.get('stroke_color', '')
        shadow_color = color_combo.get('shadow_color', '')
        shadow_opacity = color_combo.get('shadow_opacity', 0)
        shadow_angle = color_combo.get('shadow_angle', 0)
        shadow_distance = color_combo.get('shadow_distance', 0)
        shadow_size = color_combo.get('shadow_size', 0)
        shadow_blur = color_combo.get('shadow_blur', 0)

        text_swatch = self._hex_to_ansi_swatch(text_color)
        stroke_swatch = self._hex_to_ansi_swatch(stroke_color)
        shadow_swatch = self._hex_to_ansi_swatch(shadow_color)

        line = (
            f"  {color}{i}. {opt.label}{suffix}{Colors.RESET}\n"
            f"     {font_name:<30} "
            f"{text_swatch} {text_color:<12} "
            f"{stroke_swatch} {stroke_color:<12} "
            f"{shadow_swatch} {shadow_color:<12} "
            f"{int(shadow_opacity)}% {int(shadow_angle)} {int(shadow_distance)}px {int(shadow_size)}px {int(shadow_blur)}px"
        )
        self._log(line)

    def _parse_multi_selection(self, input_str: str, max_items: int) -> List[int]:
        """Parse multi-selection input (e.g., '1,2,3' or '1 2 3' or '1-3')."""
        indices = set()

        # Replace commas with spaces and split
        parts = input_str.replace(',', ' ').split()

        for part in parts:
            if '-' in part:
                # Range like "1-3"
                try:
                    start, end = part.split('-')
                    start_idx = int(start) - 1
                    end_idx = int(end) - 1
                    for idx in range(start_idx, end_idx + 1):
                        if 0 <= idx < max_items:
                            indices.add(idx)
                except ValueError:
                    continue
            else:
                # Single number
                try:
                    idx = int(part) - 1
                    if 0 <= idx < max_items:
                        indices.add(idx)
                except ValueError:
                    continue

        return sorted(list(indices))
