"""
Interaction Handler - Bridges modules and UI for user interactions.

This module provides:
1. InteractionHandler base class - defines the interface for handling interactions
2. CLIInteractionHandler - implements console-based interaction handling

The workflow manager uses an InteractionHandler to:
1. Get interaction requests from modules
2. Render UI and collect user input
3. Return responses to modules

For API mode, a different handler would return the InteractionRequest to the caller
instead of rendering UI directly.
"""

from abc import ABC, abstractmethod
from typing import Dict, Any, Optional, List

# Import from modular engine
import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'modular'))
from modular.engine.module_interface import (
    InteractionType, InteractionRequest, InteractionResponse, SelectOption
)


class InteractionHandler(ABC):
    """
    Abstract base class for handling user interactions.

    Subclasses implement how interactions are presented to users
    (CLI, Web API, GUI, etc.)
    """

    @abstractmethod
    def handle(self, request: InteractionRequest) -> InteractionResponse:
        """
        Handle an interaction request and return the user's response.

        Args:
            request: The interaction request from a module

        Returns:
            InteractionResponse with user's input
        """
        pass


class CLIInteractionHandler(InteractionHandler):
    """
    CLI-based interaction handler.

    Renders interaction requests to the console and collects user input.
    Uses the router if available for consistent terminal handling.
    """

    def __init__(self, context=None):
        """
        Initialize CLI interaction handler.

        Args:
            context: ExecutionContext with router and logger
        """
        self.context = context
        self.router = getattr(context, 'router', None) if context else None
        self.logger = getattr(context, 'logger', None) if context else None

    def _log(self, message: str):
        """Log a message using logger or print"""
        if self.logger:
            self.logger.info(message)
        else:
            print(message)

    def _log_warning(self, message: str):
        """Log a warning"""
        if self.logger:
            self.logger.warning(message)
        else:
            print(f"Warning: {message}")

    def _prompt(self, prompt: str) -> str:
        """Get user input via router or standard input"""
        if self.router:
            return self.router.prompt(prompt)
        return input(prompt).strip()

    def _prompt_multiline(self, prompt: str) -> str:
        """Get multiline input"""
        if self.router and hasattr(self.router, 'prompt'):
            return self.router.prompt(prompt, multiline=True)

        # Fallback to prompt_toolkit or basic input
        try:
            from prompt_toolkit import prompt as pt_prompt
            from prompt_toolkit.key_binding import KeyBindings

            kb = KeyBindings()

            @kb.add('escape', 'enter')
            @kb.add('c-d')
            def _(event):
                event.current_buffer.validate_and_handle()

            result = pt_prompt(prompt, multiline=True, key_bindings=kb)
            return result.strip()
        except ImportError:
            return input(prompt).strip()

    def handle(self, request: InteractionRequest) -> InteractionResponse:
        """Route to appropriate handler based on interaction type"""
        handlers = {
            InteractionType.TEXT_INPUT: self._handle_text_input,
            InteractionType.CONFIRM: self._handle_confirm,
            InteractionType.SELECT_FROM_LIST: self._handle_select_from_list,
            InteractionType.SELECT_FROM_STRUCTURED: self._handle_select_from_structured,
            InteractionType.REVIEW_GROUPED: self._handle_review_grouped,
            InteractionType.RESUME_CHOICE: self._handle_resume_choice,
            InteractionType.RETRY_OPTIONS: self._handle_retry_options,
        }

        handler = handlers.get(request.interaction_type)
        if handler:
            return handler(request)

        # Unknown type - return cancelled
        return InteractionResponse(
            interaction_id=request.interaction_id,
            cancelled=True
        )

    def _handle_text_input(self, request: InteractionRequest) -> InteractionResponse:
        """Handle text input interaction"""
        try:
            # Build prompt
            if request.default_value:
                full_prompt = f"{request.prompt} [{request.default_value}]: "
            else:
                full_prompt = f"{request.prompt}: "

            while True:
                if request.multiline:
                    user_input = self._prompt_multiline(full_prompt)
                else:
                    user_input = self._prompt(full_prompt)

                # Check for extra options (like retry triggers)
                if request.extra_options:
                    for opt in request.extra_options:
                        # Check if input matches an extra option
                        if user_input.lower() == opt.id.lower():
                            return InteractionResponse(
                                interaction_id=request.interaction_id,
                                jump_back_requested=True,
                                jump_back_target=opt.id
                            )

                # Use default if empty
                if not user_input and request.default_value:
                    user_input = request.default_value
                    break

                # Validate non-empty if required
                if not user_input and not request.allow_empty:
                    self._log_warning("Input cannot be empty. Please try again.")
                    continue

                break

            return InteractionResponse(
                interaction_id=request.interaction_id,
                value=user_input
            )

        except (KeyboardInterrupt, EOFError):
            return InteractionResponse(
                interaction_id=request.interaction_id,
                cancelled=True
            )

    def _handle_confirm(self, request: InteractionRequest) -> InteractionResponse:
        """Handle confirmation interaction"""
        try:
            # Build prompt suffix
            if request.default_confirm is True:
                suffix = " [Y/n]: "
            elif request.default_confirm is False:
                suffix = " [y/N]: "
            else:
                suffix = " [y/n]: "

            full_prompt = request.prompt + suffix

            while True:
                user_input = self._prompt(full_prompt).lower()

                # Use default if empty
                if not user_input and request.default_confirm is not None:
                    return InteractionResponse(
                        interaction_id=request.interaction_id,
                        value=request.default_confirm
                    )

                if not user_input:
                    self._log_warning("Please answer yes or no.")
                    continue

                if user_input in ['y', 'yes']:
                    return InteractionResponse(
                        interaction_id=request.interaction_id,
                        value=True
                    )
                elif user_input in ['n', 'no']:
                    return InteractionResponse(
                        interaction_id=request.interaction_id,
                        value=False
                    )
                else:
                    self._log_warning("Please answer with 'y' or 'n'.")

        except (KeyboardInterrupt, EOFError):
            return InteractionResponse(
                interaction_id=request.interaction_id,
                cancelled=True
            )

    def _handle_select_from_list(self, request: InteractionRequest) -> InteractionResponse:
        """Handle selection from list interaction"""
        try:
            # Display prompt and title
            if request.title:
                self._log(f"\n{request.title}")
            if request.prompt:
                self._log(request.prompt)

            # Display options
            for i, opt in enumerate(request.options, 1):
                if opt.description:
                    self._log(f"  {i}. {opt.label} - {opt.description}")
                else:
                    self._log(f"  {i}. {opt.label}")

            # Display extra options (like retry, jump back)
            extra_start = len(request.options) + 1
            for i, opt in enumerate(request.extra_options, extra_start):
                self._log(f"  {i}. {opt.label}")

            total_options = len(request.options) + len(request.extra_options)
            is_multi = request.max_selections > 1

            # Build input prompt
            if is_multi:
                input_prompt = f"Select option(s) (1-{total_options}, comma-separated): "
            elif request.default_selection is not None:
                input_prompt = f"Select option (1-{total_options}) [{request.default_selection + 1}]: "
            else:
                input_prompt = f"Select option (1-{total_options}): "

            while True:
                user_input = self._prompt(input_prompt)

                # Handle default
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
                        if ',' in user_input:
                            selections = [int(s.strip()) for s in user_input.split(',')]
                        else:
                            selections = [int(s) for s in user_input.split()]
                    else:
                        selections = [int(user_input)]

                    # Validate and process
                    selected_indices = []
                    selected_options = []

                    for sel in selections:
                        if sel < 1 or sel > total_options:
                            self._log_warning(f"Selection {sel} is out of range (1-{total_options}).")
                            selected_indices = []
                            break

                        idx = sel - 1
                        if idx < len(request.options):
                            # Regular option
                            opt = request.options[idx]
                            selected_indices.append(idx)
                            selected_options.append({
                                "id": opt.id,
                                "label": opt.label,
                                "description": opt.description,
                                "metadata": opt.metadata
                            })
                        else:
                            # Extra option (retry, jump back, etc.)
                            extra_idx = idx - len(request.options)
                            extra_opt = request.extra_options[extra_idx]

                            # Check if it's a jump back option
                            if extra_opt.id.startswith("restart_") or "jump" in extra_opt.id.lower():
                                return InteractionResponse(
                                    interaction_id=request.interaction_id,
                                    jump_back_requested=True,
                                    jump_back_target=extra_opt.id
                                )
                            elif extra_opt.id in ["retry", "refine"]:
                                return InteractionResponse(
                                    interaction_id=request.interaction_id,
                                    retry_requested=True
                                )

                    if selected_indices:
                        value = selected_options[0]["label"] if len(selected_options) == 1 else ", ".join(o["label"] for o in selected_options)
                        return InteractionResponse(
                            interaction_id=request.interaction_id,
                            selected_indices=selected_indices,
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

    def _handle_select_from_structured(self, request: InteractionRequest) -> InteractionResponse:
        """Handle selection from structured/hierarchical data"""
        # For now, delegate to select_from_list with flattened options
        # The module should prepare the options in a flat format
        return self._handle_select_from_list(request)

    def _handle_review_grouped(self, request: InteractionRequest) -> InteractionResponse:
        """Handle review of grouped prompts"""
        try:
            # Display title
            self._log("")
            self._log("=" * 80)
            self._log(request.title or "Review Generated Content")
            self._log("=" * 80)

            # Display grouped content from display_data
            groups = request.groups
            group_names = list(groups.keys())

            for idx, (group_name, group_data) in enumerate(groups.items(), 1):
                self._log("")
                self._log(f"{idx}. {group_name.upper()} GROUP")
                self._log("-" * 40)

                # Display group content
                if isinstance(group_data, dict):
                    for key, value in group_data.items():
                        self._log(f"\n{key}:")
                        self._log("-" * 40)
                        if isinstance(value, str):
                            for line in value.split('\n'):
                                self._log(line)
                        else:
                            self._log(str(value))
                elif isinstance(group_data, list):
                    for item in group_data:
                        self._log(str(item))

            # Show options
            self._log("")
            self._log("=" * 80)
            self._log("Options:")
            for idx, group_name in enumerate(group_names, 1):
                self._log(f"  {idx}. Regenerate {group_name.upper()} group")

            # Show extra options (jump back, etc.)
            next_num = len(group_names) + 1
            for opt in request.extra_options:
                self._log(f"  {next_num}. {opt.label}")
                next_num += 1

            self._log("")
            self._log("Press Enter to accept all")
            self._log("Or enter group numbers to regenerate (comma-separated)")
            self._log("Or enter 'r' to regenerate all")

            user_input = self._prompt("> ")

            # Handle input
            if not user_input:
                return InteractionResponse(
                    interaction_id=request.interaction_id,
                    value="accepted"
                )

            if user_input.lower() == 'r':
                return InteractionResponse(
                    interaction_id=request.interaction_id,
                    retry_requested=True,
                    retry_groups=group_names
                )

            # Check for extra options
            try:
                sel = int(user_input.strip())
                extra_start = len(group_names) + 1
                if sel >= extra_start and sel < extra_start + len(request.extra_options):
                    extra_opt = request.extra_options[sel - extra_start]
                    return InteractionResponse(
                        interaction_id=request.interaction_id,
                        jump_back_requested=True,
                        jump_back_target=extra_opt.id
                    )
            except ValueError:
                pass

            # Parse group selections
            try:
                selections = [int(x.strip()) for x in user_input.split(',')]
                retry_groups = []
                for sel in selections:
                    if 1 <= sel <= len(group_names):
                        retry_groups.append(group_names[sel - 1])

                if retry_groups:
                    return InteractionResponse(
                        interaction_id=request.interaction_id,
                        retry_requested=True,
                        retry_groups=retry_groups
                    )
            except ValueError:
                pass

            # Default to accepted
            return InteractionResponse(
                interaction_id=request.interaction_id,
                value="accepted"
            )

        except (KeyboardInterrupt, EOFError):
            return InteractionResponse(
                interaction_id=request.interaction_id,
                cancelled=True
            )

    def _handle_resume_choice(self, request: InteractionRequest) -> InteractionResponse:
        """Handle workflow resume choice"""
        try:
            self._log("")
            self._log("=" * 80)
            self._log(request.title or "SAVED WORKFLOW STATE DETECTED")
            self._log("=" * 80)

            # Display context info
            ctx = request.context
            if ctx.get('completed_step'):
                self._log(f"Last completed step: {ctx['completed_step']}")
            if ctx.get('timestamp'):
                self._log(f"Saved at: {ctx['timestamp']}")
            if ctx.get('next_step'):
                self._log(f"Next step would be: {ctx['next_step']}")

            self._log("")

            while True:
                self._log("Type 'r' to RESUME, 'f' to start FRESH: ")
                user_input = self._prompt("> ").lower().strip()

                if user_input == 'r':
                    return InteractionResponse(
                        interaction_id=request.interaction_id,
                        value="resume"
                    )
                elif user_input == 'f':
                    return InteractionResponse(
                        interaction_id=request.interaction_id,
                        value="fresh"
                    )
                else:
                    self._log_warning("Invalid input. Please type 'r' to resume or 'f' for fresh.")

        except (KeyboardInterrupt, EOFError):
            return InteractionResponse(
                interaction_id=request.interaction_id,
                value="fresh"  # Default to fresh on interrupt
            )

    def _handle_retry_options(self, request: InteractionRequest) -> InteractionResponse:
        """Handle retry parameter modification"""
        try:
            self._log("")
            self._log("=" * 80)
            self._log(request.title or "Retry Options")
            self._log("=" * 80)

            # Display modifiable parameters
            params = request.options  # Using options for parameters
            self._log("")
            self._log("Modify parameters for regeneration:")
            self._log("")

            for i, param in enumerate(params, 1):
                if param.description:
                    self._log(f"  {i}. {param.label} - {param.description}")
                else:
                    self._log(f"  {i}. {param.label}")

            # Show feedback option if available
            feedback_enabled = request.context.get('feedback_enabled', False)
            feedback_num = None
            if feedback_enabled:
                feedback_num = len(params) + 1
                self._log(f"  {feedback_num}. feedback - Add feedback/guidance")

            self._log("")
            self._log("Press Enter to continue, or select option to modify:")

            modified_params = {}
            feedback_text = None

            while True:
                selection = self._prompt("> ")

                if not selection:
                    break

                try:
                    sel_num = int(selection)

                    if feedback_enabled and sel_num == feedback_num:
                        self._log("")
                        self._log("Enter your feedback/guidance:")
                        feedback_text = self._prompt_multiline("> ")
                        if feedback_text:
                            self._log(f"Feedback recorded")
                        continue

                    if 1 <= sel_num <= len(params):
                        param = params[sel_num - 1]
                        self._log(f"Current value for '{param.label}': {param.metadata.get('current_value', 'N/A')}")
                        new_value = self._prompt("Enter new value: ")

                        # Try to parse as number
                        try:
                            if '.' in new_value:
                                new_value = float(new_value)
                            else:
                                new_value = int(new_value)
                        except ValueError:
                            pass

                        modified_params[param.id] = new_value
                        self._log(f"Set {param.label} = {new_value}")
                    else:
                        self._log_warning("Invalid selection")
                except ValueError:
                    self._log_warning("Please enter a number or press Enter to continue")

            return InteractionResponse(
                interaction_id=request.interaction_id,
                value=modified_params,
                custom_value=feedback_text
            )

        except (KeyboardInterrupt, EOFError):
            return InteractionResponse(
                interaction_id=request.interaction_id,
                cancelled=True
            )


class APIInteractionHandler(InteractionHandler):
    """
    API-based interaction handler.

    Instead of rendering UI, this handler stores the interaction request
    and returns a special response indicating that user input is needed.

    The workflow manager checks for this and returns control to the API caller.
    """

    def __init__(self):
        self.pending_request: Optional[InteractionRequest] = None

    def handle(self, request: InteractionRequest) -> InteractionResponse:
        """
        Store the request and return a 'pending' response.

        The workflow manager should check for this and pause execution.
        """
        self.pending_request = request

        # Return a response indicating we need external input
        return InteractionResponse(
            interaction_id=request.interaction_id,
            cancelled=False,
            # Special marker that workflow manager checks
            value="__AWAITING_INPUT__"
        )

    def get_pending_request(self) -> Optional[InteractionRequest]:
        """Get the pending interaction request for API response"""
        return self.pending_request

    def clear_pending(self):
        """Clear the pending request after it's been handled"""
        self.pending_request = None
