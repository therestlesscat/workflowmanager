"""
ReviewGroupedStrategy - Handles review of grouped content with per-group feedback.
"""

from contracts import InteractionRequest, InteractionResponse
from .base import InteractionStrategy
from .mixins import SchemaRenderMixin, RetryableMixin
from ..colors import Colors


class ReviewGroupedStrategy(InteractionStrategy, SchemaRenderMixin, RetryableMixin):
    """Strategy for handling review of grouped content with feedback options."""

    def handle(self, request: InteractionRequest) -> InteractionResponse:
        """Handle review of grouped prompts with per-group feedback option."""
        try:
            # Display title
            self._log("")
            self._log("=" * 80)
            self._log(request.title or "Review Generated Content")
            self._log("=" * 80)

            # Get data and schema from display_data
            display_data = request.display_data or {}
            data = display_data.get('data', {})
            schema = display_data.get('schema', {})
            retryable = display_data.get('retryable')

            # Configure template resolution based on resolver_schema
            self._set_resolver_context(request.resolver_schema)

            # Find the root data and schema for groups
            root_data = data
            root_schema = schema

            if schema.get('type') == 'object' and schema.get('properties'):
                for prop_key, prop_schema in schema['properties'].items():
                    if prop_schema.get('type') == 'object' and prop_schema.get('display', True):
                        if prop_key in data:
                            root_data = data[prop_key]
                            root_schema = prop_schema
                            break

            # Fall back to request.groups if no data
            groups = root_data if isinstance(root_data, dict) else request.groups or {}
            group_schema = root_schema.get('properties', {}) if root_schema else {}
            group_names = list(groups.keys())

            for idx, (group_name, group_data) in enumerate(groups.items(), 1):
                group_prop_schema = group_schema.get(group_name, {})
                display_label = group_prop_schema.get('display_label', group_name.replace('_', ' ').title())

                self._log("")
                self._log(f"{Colors.BOLD}{idx}. {display_label.upper()}{Colors.RESET}")
                self._log("-" * 40)

                # Display group content using schema
                self._log(f"{Colors.DIM}DEBUG: group_prop_schema keys: {list(group_prop_schema.keys())}{Colors.RESET}")
                if 'properties' in group_prop_schema:
                    self._log(f"{Colors.DIM}DEBUG: properties keys: {list(group_prop_schema['properties'].keys())}{Colors.RESET}")
                    for pk, pv in group_prop_schema['properties'].items():
                        self._log(f"{Colors.DIM}DEBUG: {pk} has display_format: {'display_format' in pv}{Colors.RESET}")
                self._display_review_content(group_data, group_prop_schema, indent=0)

            # Show options menu
            self._log("")
            self._log("=" * 80)

            shortcut_map = {}
            number_map = {}
            per_group_feedback = False

            if retryable:
                self._log("Options:")

                # Check if per_group feedback is enabled
                for opt in retryable.get('options', []):
                    feedback_config = opt.get('feedback', {})
                    if feedback_config.get('per_group', False):
                        per_group_feedback = True
                        break

                if per_group_feedback:
                    for idx, group_name in enumerate(group_names, 1):
                        self._log(f"  {idx}. Provide feedback for {group_name.upper()} group")
                    self._log("")

                shortcut_map, numbered_options = self._display_retryable_options(retryable, group_names)
                number_map = self._display_retryable_numbered_options(
                    numbered_options,
                    len(group_names) + 1 if per_group_feedback else 1
                )

            self._log("")

            # Collect feedback loop
            collected_feedback = {}

            while True:
                user_input = self._prompt("> ").strip()

                # Check if we have per-group feedback collected and user pressed Enter
                if not user_input and collected_feedback:
                    feedback_text = "\n".join([
                        f"[{group}]: {fb}" for group, fb in collected_feedback.items()
                    ])
                    return InteractionResponse(
                        interaction_id=request.interaction_id,
                        retry_requested=True,
                        retry_groups=list(collected_feedback.keys()),
                        retry_feedback=feedback_text
                    )

                # Check retryable options
                if retryable:
                    retryable_response = self._handle_retryable_input(
                        user_input, retryable, shortcut_map, number_map,
                        request.interaction_id, group_names
                    )
                    if retryable_response:
                        return retryable_response

                    # Check for per-group feedback selection
                    if per_group_feedback:
                        try:
                            sel = int(user_input)
                            if 1 <= sel <= len(group_names):
                                group_name = group_names[sel - 1]
                                self._log("")
                                self._log(f"Enter feedback for {group_name.upper()} group:")
                                self._log(f"{Colors.DIM}(Press Escape+Enter or Ctrl+D when done){Colors.RESET}")

                                feedback = self._get_multiline_input()
                                if feedback:
                                    collected_feedback[group_name] = feedback
                                    self._log(f"{Colors.GREEN}Feedback recorded for {group_name.upper()}{Colors.RESET}")

                                    self._log("")
                                    self._log(f"{Colors.CYAN}Feedback collected for: {', '.join(collected_feedback.keys())}{Colors.RESET}")
                                    self._log(f"{Colors.DIM}Press Enter to regenerate with feedback, or select another group{Colors.RESET}")
                                    continue
                                else:
                                    self._log(f"{Colors.DIM}Using default feedback{Colors.RESET}")
                                    default_feedback = ""
                                    for opt in retryable.get('options', []):
                                        if opt.get('mode') == 'retry':
                                            fb_config = opt.get('feedback', {})
                                            default_feedback = fb_config.get('default_message', '')
                                            break
                                    return InteractionResponse(
                                        interaction_id=request.interaction_id,
                                        retry_requested=True,
                                        retry_groups=[group_name],
                                        retry_feedback=f"[{group_name}]: {default_feedback}" if default_feedback else ""
                                    )
                        except ValueError:
                            pass

                if user_input:
                    self._log_warning("Invalid input.")

        except (KeyboardInterrupt, EOFError):
            return InteractionResponse(
                interaction_id=request.interaction_id,
                cancelled=True
            )
