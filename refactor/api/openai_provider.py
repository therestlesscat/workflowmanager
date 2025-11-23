"""
OpenAI API provider implementation.

Copied from workflow_processor.py:55-124
"""

import os
import time
import threading
import json
from typing import List, Dict, Optional
from openai import OpenAI
from .base_provider import BaseAIProvider


def timer_worker(stop_event, logger=None):
    """Background worker to display elapsed time during API calls."""
    start_time = time.time()
    while not stop_event.is_set():
        elapsed = time.time() - start_time
        print(f"\rWaiting for API response... {elapsed:.1f}s", end="", flush=True)
        time.sleep(0.1)  # Update every 0.1 seconds


class OpenAIProvider(BaseAIProvider):
    """OpenAI API provider implementation."""

    # Copied from workflow_processor.py:55-62
    def __init__(self, model: str = "gpt-4o-2024-08-06", logger=None, config: dict = None):
        """
        Initialize OpenAI provider.

        Args:
            model: The model to use (default: gpt-4o-2024-08-06)
            logger: Logger instance
            config: Configuration dict with optional 'api_key_file' field
        """
        self.model = model
        self.logger = logger
        self.config = config or {}

        # Debug log AI config (without API key)
        if self.logger:
            config_display = {k: v for k, v in self.config.items() if k != 'api_key'}
            self.logger.debug(f"AI Config: {json.dumps(config_display, indent=2)}")
            self.logger.debug(f"Model: {self.model}")

        # Load API key from file or environment variable
        api_key = self._load_api_key()
        self.client = OpenAI(api_key=api_key)

    def _load_api_key(self) -> str:
        """Load OpenAI API key from file or environment variable."""
        # Try to load from file first (if specified in config)
        api_key_file = self.config.get('api_key_file')
        if api_key_file:
            try:
                with open(api_key_file, 'r', encoding='utf-8') as f:
                    return f.read().strip()
            except FileNotFoundError:
                if self.logger:
                    self.logger.error(f"API key file not found: {api_key_file}")
                raise

        # Fall back to environment variable
        api_key = os.getenv("OPENAI_API_KEY")
        if not api_key:
            error_msg = "OpenAI API key not found. Please either:\n"
            error_msg += "  1. Set OPENAI_API_KEY environment variable, or\n"
            error_msg += "  2. Specify 'api_key_file' in ai_config.json"
            if self.logger:
                self.logger.error(error_msg)
            raise ValueError(error_msg)

        return api_key


    def get_provider_name(self) -> str:
        """Get the provider name for display purposes."""
        use_responses = self.config.get('use_responses_api', False)
        return f"OpenAI ({'Responses API' if use_responses else 'Chat Completions'})"

    # Copied from workflow_processor.py:64-124
    def call_api(
        self,
        messages: List[Dict],
        response_format: Optional[Dict] = None,
        cancel_event: Optional[threading.Event] = None
    ) -> str:
        """
        Call OpenAI API with optional cancellation support.

        Args:
            messages: List of message dicts
            response_format: Optional response format for structured output
            cancel_event: Optional Event to check for cancellation

        Returns:
            str: Response content

        Raises:
            KeyboardInterrupt: If cancel_event is set during API call
        """
        max_retries = 3
        base_delay = 2

        for attempt in range(max_retries):
            # Check for cancellation before API call
            if cancel_event and cancel_event.is_set():
                raise KeyboardInterrupt("Workflow cancelled by user (Ctrl+Q)")

            # Start timer thread to show elapsed time
            stop_timer = threading.Event()
            timer_thread = threading.Thread(target=timer_worker, args=(stop_timer, self.logger))
            timer_thread.daemon = True
            timer_thread.start()

            try:
                # Prepare API call arguments
                api_args = {
                    "model": self.model,
                    "messages": messages
                }

                # Add response_format only if provided
                if response_format:
                    api_args["response_format"] = response_format

                # Debug log request body
                if self.logger:
                    self.logger.debug(f"API Request: {json.dumps(api_args, indent=2)}")

                # Make the API call
                response = self.client.chat.completions.create(**api_args)

                # Debug log response
                if self.logger:
                    response_content = response.choices[0].message.content

                    # Try to format as indented JSON if possible
                    try:
                        parsed_json = json.loads(response_content)
                        formatted_response = json.dumps(parsed_json, indent=2)
                        self.logger.debug("API Response:" + "\n" + formatted_response)
                    except (json.JSONDecodeError, TypeError):
                        # Not JSON, log as-is
                        self.logger.debug(f"API Response: {response_content}")

                    # Log token usage
                    if hasattr(response, 'usage') and response.usage:
                        usage_dict = {
                            "completion_tokens": response.usage.completion_tokens,
                            "prompt_tokens": response.usage.prompt_tokens,
                            "total_tokens": response.usage.total_tokens
                        }
                        # Add any additional fields from usage
                        if hasattr(response.usage, 'completion_tokens_details'):
                            usage_dict["completion_tokens_details"] = response.usage.completion_tokens_details
                        if hasattr(response.usage, 'prompt_tokens_details'):
                            usage_dict["prompt_tokens_details"] = response.usage.prompt_tokens_details

                        self.logger.debug("Token Usage:" + "\n" + json.dumps(usage_dict, indent=2, default=str))

                # Check for cancellation after API call
                if cancel_event and cancel_event.is_set():
                    raise KeyboardInterrupt("Workflow cancelled by user (Ctrl+Q)")

                return response_content

            except KeyboardInterrupt:
                # Re-raise keyboard interrupt
                raise

            except Exception as e:
                if attempt < max_retries - 1:
                    delay = base_delay * (2 ** attempt)
                    if self.logger:
                        self.logger.warning(
                            f"API call failed (attempt {attempt + 1}/{max_retries}): {str(e)}. "
                            f"Retrying in {delay}s..."
                        )
                    time.sleep(delay)
                else:
                    if self.logger:
                        self.logger.error(f"API call failed after {max_retries} attempts: {str(e)}")
                    raise

            finally:
                # Stop timer and clean up the line
                stop_timer.set()
                timer_thread.join(timeout=0.5)  # Wait max 0.5s for thread to finish
                print("\r" + " " * 50 + "\r", end="", flush=True)  # Clear the timer line
                print()  # Move to next line
