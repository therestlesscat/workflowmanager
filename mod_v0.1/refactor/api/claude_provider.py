"""
Claude API provider implementation.

Copied from workflow_processor.py:127-179
"""

import os
import time
import threading
import json
from typing import List, Dict, Optional
import anthropic
from .base_provider import BaseAIProvider


def timer_worker(stop_event, logger=None):
    """Background worker to display elapsed time during API calls."""
    start_time = time.time()
    while not stop_event.is_set():
        elapsed = time.time() - start_time
        print(f"\rWaiting for API response... {elapsed:.1f}s", end="", flush=True)
        time.sleep(0.1)  # Update every 0.1 seconds


class ClaudeProvider(BaseAIProvider):
    """Claude API provider implementation."""

    # Copied from workflow_processor.py:127-134
    def __init__(self, model: str = "claude-3-5-sonnet-20241022", logger=None, config: dict = None):
        """
        Initialize Claude provider.

        Args:
            model: The model to use (default: claude-3-5-sonnet-20241022)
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
        self.client = anthropic.Anthropic(api_key=api_key)

    def _load_api_key(self) -> str:
        """Load Claude API key from file or environment variable."""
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
        api_key = os.getenv("ANTHROPIC_API_KEY")
        if not api_key:
            error_msg = "Claude API key not found. Please either:\n"
            error_msg += "  1. Set ANTHROPIC_API_KEY environment variable, or\n"
            error_msg += "  2. Specify 'api_key_file' in ai_config.json"
            if self.logger:
                self.logger.error(error_msg)
            raise ValueError(error_msg)

        return api_key


    def get_provider_name(self) -> str:
        """Get the provider name for display purposes."""
        return "Claude (Anthropic)"

    # Copied from workflow_processor.py:136-179
    def call_api(
        self,
        messages: List[Dict],
        response_format: Optional[Dict] = None,
        cancel_event: Optional[threading.Event] = None
    ) -> str:
        """
        Call Claude API with optional cancellation support.

        Note: Claude doesn't support response_format, so it's ignored.

        Args:
            messages: List of message dicts
            response_format: Ignored for Claude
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
                # Extract system message if present
                system_message = None
                user_messages = []

                for msg in messages:
                    if msg["role"] == "system":
                        system_message = msg["content"]
                    else:
                        user_messages.append(msg)

                # Debug log request body
                if self.logger:
                    request_data = {
                        "model": self.model,
                        "max_tokens": 4096,
                        "system": system_message if system_message else "",
                        "messages": user_messages
                    }
                    self.logger.debug(f"API Request: {json.dumps(request_data, indent=2)}")

                # Make the API call
                response = self.client.messages.create(
                    model=self.model,
                    max_tokens=4096,
                    system=system_message if system_message else "",
                    messages=user_messages
                )

                # Debug log response
                if self.logger:
                    response_content = response.content[0].text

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
                            "input_tokens": response.usage.input_tokens,
                            "output_tokens": response.usage.output_tokens
                        }
                        # Add any additional fields from usage
                        for attr in dir(response.usage):
                            if not attr.startswith('_') and attr not in ['input_tokens', 'output_tokens']:
                                value = getattr(response.usage, attr, None)
                                if value is not None and not callable(value):
                                    usage_dict[attr] = value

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
