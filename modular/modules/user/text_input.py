"""
Text Input Module - Get text input from user
"""

from typing import Dict, Any, List, Optional
from engine.module_interface import (
    Module, ModuleInput, ModuleOutput, ModuleExecutionError,
    InteractionType, InteractionRequest, InteractionResponse, SelectOption
)


class TextInputModule(Module):
    """
    Module for getting text input from user via terminal.

    Inputs:
        - prompt: Text prompt to display to user
        - default: Default value if user presses Enter (optional)
        - allow_empty: Whether to allow empty input (default: False)

    Outputs:
        - value: User's input as string
    """

    @property
    def module_id(self) -> str:
        return "user.text_input"

    @property
    def inputs(self) -> List[ModuleInput]:
        return [
            ModuleInput(
                name="prompt",
                type="string",
                required=True,
                description="Prompt text to display to user"
            ),
            ModuleInput(
                name="default",
                type="string",
                required=False,
                default="",
                description="Default value if user presses Enter"
            ),
            ModuleInput(
                name="allow_empty",
                type="boolean",
                required=False,
                default=False,
                description="Whether to allow empty input"
            ),
            ModuleInput(
                name="retry_trigger_keyword",
                type="string",
                required=False,
                default=None,
                description="Keyword to trigger retry menu (e.g., 'r'). If provided and user enters this keyword, a retry menu will be shown"
            ),
            ModuleInput(
                name="retry_options",
                type="object",
                required=False,
                default={},
                description="Dict of retry/jump_back options to show when retry trigger is activated. Format: {option_id: {description, ...}}"
            )
        ]

    @property
    def outputs(self) -> List[ModuleOutput]:
        return [
            ModuleOutput(
                name="value",
                type="string",
                description="User's input text"
            ),
            ModuleOutput(
                name="jump_back_requested",
                type="boolean",
                description="Whether jump back was requested via retry trigger"
            ),
            ModuleOutput(
                name="jump_back_target",
                type="string",
                description="Target for jump back (option ID from retry menu)"
            )
        ]

    def requires_interaction(self) -> bool:
        """This module always requires user interaction"""
        return True

    def get_interaction_request(
        self,
        inputs: Dict[str, Any],
        context
    ) -> Optional[InteractionRequest]:
        """Build the interaction request for text input"""
        prompt = inputs['prompt']
        default = self.get_input_value(inputs, 'default')
        allow_empty = self.get_input_value(inputs, 'allow_empty')
        retry_options = self.get_input_value(inputs, 'retry_options')

        # Build extra options from retry_options
        extra_opts = []
        if retry_options:
            for opt_id, opt_config in retry_options.items():
                extra_opts.append(SelectOption(
                    id=opt_id,
                    label=opt_config.get('description', opt_id),
                    description="",
                    metadata=opt_config
                ))

        return InteractionRequest(
            interaction_type=InteractionType.TEXT_INPUT,
            interaction_id=f"text_input_{id(self)}",
            prompt=prompt,
            default_value=default or "",
            allow_empty=allow_empty,
            multiline=False,
            extra_options=extra_opts,
            context={
                "module_id": self.module_id
            }
        )

    def execute_with_response(
        self,
        inputs: Dict[str, Any],
        context,
        response: InteractionResponse
    ) -> Dict[str, Any]:
        """Execute with the user's text input response"""
        if response.cancelled:
            raise ModuleExecutionError(
                self.module_id,
                "User cancelled input",
                None
            )

        # Check for jump back
        if response.jump_back_requested:
            return {
                "value": "",
                "jump_back_requested": True,
                "jump_back_target": response.jump_back_target
            }

        # Normal text input
        value = response.value if response.value else ""
        default = self.get_input_value(inputs, 'default')

        # Apply default if empty
        if not value and default:
            value = default

        return {
            "value": value,
            "jump_back_requested": False,
            "jump_back_target": ""
        }

    def _show_retry_menu(self, retry_options: Dict[str, Dict[str, str]], context) -> Optional[str]:
        """
        Display retry menu and get user selection (legacy CLI mode)

        Args:
            retry_options: Dict mapping option IDs to {description, target_step_id, target_module_name}
            context: Execution context

        Returns:
            Selected option ID or None if cancelled
        """
        context.logger.info("\n" + "=" * 80)
        context.logger.info("RETRY OPTIONS")
        context.logger.info("=" * 80)

        options_list = list(retry_options.items())
        for idx, (option_id, option_config) in enumerate(options_list, 1):
            description = option_config.get('description', option_id)
            context.logger.info(f"{idx}. {description}")

        context.logger.info(f"{len(options_list) + 1}. Cancel (continue with current input)")
        context.logger.info("=" * 80 + "\n")

        while True:
            if hasattr(context, 'router') and context.router:
                user_input = context.router.prompt(f"Select option (1-{len(options_list) + 1}): ").strip()
            else:
                user_input = input(f"Select option (1-{len(options_list) + 1}): ").strip()

            try:
                selection = int(user_input)
                if 1 <= selection <= len(options_list):
                    option_id = options_list[selection - 1][0]
                    return option_id
                elif selection == len(options_list) + 1:
                    # Cancel - return None
                    return None
                else:
                    context.logger.warning(f"Please enter a number between 1 and {len(options_list) + 1}.")
            except ValueError:
                context.logger.warning(f"Invalid input. Please enter a number.")

    def execute(self, inputs: Dict[str, Any], context) -> Dict[str, Any]:
        """
        Execute text input (legacy interactive mode).

        This method is kept for backward compatibility with CLI mode.
        """
        try:
            prompt = inputs['prompt']
            default = self.get_input_value(inputs, 'default')
            allow_empty = self.get_input_value(inputs, 'allow_empty')
            retry_trigger_keyword = self.get_input_value(inputs, 'retry_trigger_keyword')
            retry_options = self.get_input_value(inputs, 'retry_options')

            while True:
                # Display prompt with default if provided
                if default:
                    full_prompt = f"{prompt} [{default}]: "
                else:
                    full_prompt = f"{prompt}: "

                # Get input
                # Use router if available, otherwise fall back to input()

                if hasattr(context, "router") and context.router:

                    user_input = context.router.prompt(full_prompt)

                else:

                    user_input = input(full_prompt).strip()

                # Check if retry trigger keyword was entered
                if retry_trigger_keyword and user_input.lower() == retry_trigger_keyword.lower():
                    # Show retry menu if retry_options are provided
                    if retry_options and len(retry_options) > 0:
                        selected_option = self._show_retry_menu(retry_options, context)
                        if selected_option is None:
                            # User cancelled - continue with input loop
                            continue
                        # Return jump back request with selected target
                        return {
                            "value": "",
                            "jump_back_requested": True,
                            "jump_back_target": selected_option
                        }
                    else:
                        # No retry options configured - just set flag (backwards compatibility)
                        return {
                            "value": "",
                            "jump_back_requested": True,
                            "jump_back_target": ""
                        }

                # Use default if empty and default provided
                if not user_input and default:
                    user_input = default
                    break

                # Check if empty input is allowed
                if not user_input and not allow_empty and not default:
                    context.logger.warning("Input cannot be empty. Please try again.")
                    continue

                break

            return {
                "value": user_input,
                "jump_back_requested": False,
                "jump_back_target": ""
            }

        except KeyboardInterrupt:
            raise ModuleExecutionError(
                self.module_id,
                "User interrupted input",
                None
            )
        except EOFError:
            raise ModuleExecutionError(
                self.module_id,
                "Input stream closed",
                None
            )
        except Exception as e:
            raise ModuleExecutionError(
                self.module_id,
                f"Failed to get user input: {str(e)}",
                e
            )
