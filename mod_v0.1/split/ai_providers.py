"""
AI Provider classes for OpenAI and Claude APIs.
Extracted from workflow_processor.py - no changes to logic.
"""

from abc import ABC, abstractmethod
from typing import Dict, Optional, Any, List
import json
import logging
import os
from openai import OpenAI
from anthropic import Anthropic
import time
import threading
import requests

class AIProvider(ABC):
    """Abstract base class for AI providers."""

    def __init__(self, config: Dict, logger: logging.Logger):
        self.config = config
        self.logger = logger
        self.api_key = self._load_api_key()

    @abstractmethod
    def _load_api_key(self) -> str:
        """Load API key from file."""
        pass

    @abstractmethod
    def call_api(self, messages: List[Dict], response_format: Optional[Dict] = None, cancel_event: Optional[threading.Event] = None) -> str:
        """Make API call and return response content."""
        pass

    @abstractmethod
    def get_provider_name(self) -> str:
        """Get the provider name."""
        pass

class OpenAIProvider(AIProvider):
    """OpenAI API provider implementation."""

    def __init__(self, config: Dict, logger: logging.Logger):
        super().__init__(config, logger)

        # Debug log AI config (without API key)
        if self.logger:
            config_display = {k: v for k, v in self.config.items() if 'key' not in k.lower()}
            self.logger.debug(f"AI Config: {json.dumps(config_display, indent=2)}")
            self.logger.debug(f"Model: {self.config.get('model', 'not specified')}")

        # Parse timeout configuration
        timeout_config = self.config.get('timeout', {'connect': 30, 'read': 300})
        if isinstance(timeout_config, dict):
            self.timeout = (
                timeout_config.get('connect', 30),
                timeout_config.get('read', 300)
            )
        else:
            # Fallback to default if invalid format
            self.timeout = (30, 300)

    def _load_api_key(self) -> str:
        """Load OpenAI API key from file."""
        api_key_file = self.config.get('api_key_file', 'OPENAI_API_KEY.txt')
        try:
            with open(api_key_file, 'r', encoding='utf-8') as f:
                return f.read().strip()
        except FileNotFoundError:
            self.logger.error(f"API key file not found: {api_key_file}")
            raise

    def get_provider_name(self) -> str:
        use_responses = self.config.get('use_responses_api', False)
        return f"OpenAI ({'Responses API' if use_responses else 'Chat Completions'})"

    def call_api(self, messages: List[Dict], response_format: Optional[Dict] = None, cancel_event: Optional[threading.Event] = None) -> str:
        """Make OpenAI API call."""
        use_responses_api = self.config.get('use_responses_api', False)

        if use_responses_api:
            return self._call_responses_api(messages, response_format, cancel_event)
        else:
            return self._call_chat_completions_api(messages, response_format, cancel_event)

    def _call_chat_completions_api(self, messages: List[Dict], response_format: Optional[Dict] = None, cancel_event: Optional[threading.Event] = None) -> str:
        """Make OpenAI Chat Completions API call."""
        url = "https://api.openai.com/v1/chat/completions"
        headers = {
            "Content-Type": "application/json",
            "Authorization": f"Bearer {self.api_key}"
        }

        payload = {
            "model": self.config.get('model', 'gpt-5'),
            "messages": messages,
            "max_completion_tokens": self.config.get('max_completion_tokens', 100000)
        }

        if response_format:
            payload["response_format"] = response_format

        # Debug log
        self._log_request(url, payload, messages, response_format)

        # Make request with timer and interrupt handling
        stop_timer = threading.Event()
        timer_thread = threading.Thread(target=timer_worker, args=(stop_timer, self.logger))
        timer_thread.daemon = True
        timer_thread.start()

        # Run request in separate thread so we can check for interrupts
        response_container = {'response': None, 'error': None}
        request_complete = threading.Event()

        def make_request():
            try:
                response_container['response'] = requests.post(url, headers=headers, json=payload, timeout=self.timeout)
            except Exception as e:
                response_container['error'] = e
            finally:
                request_complete.set()

        request_thread = threading.Thread(target=make_request)
        request_thread.daemon = True
        request_thread.start()

        # Poll for completion or keyboard interrupt
        try:
            while not request_complete.is_set():
                request_complete.wait(timeout=0.1)  # Check every 100ms
        except KeyboardInterrupt:
            # User pressed Ctrl+C - cancel the workflow
            self.logger.warning("\n\n⚠️  API call cancelled by user (Ctrl+C)")
            stop_timer.set()
            timer_thread.join()
            print("\r" + " " * 50 + "\r", end="", flush=True)
            print()
            raise
        finally:
            stop_timer.set()
            timer_thread.join()
            print("\r" + " " * 50 + "\r", end="", flush=True)
            print()

        # Check if request had an error
        if response_container['error']:
            raise response_container['error']

        response = response_container['response']

        if response.status_code != 200:
            self.logger.error(f"API Error Response: {response.text}")
        response.raise_for_status()

        result = response.json()
        self._log_response(result)

        # Extract content
        choices = result.get('choices', [])
        if not choices:
            raise ValueError("No choices in API response")

        choice = choices[0]
        if choice.get('finish_reason') == 'length':
            raise ValueError("Response exceeded maximum token limit.")

        content = choice['message'].get('content')
        if not content:
            raise ValueError("Empty response content")

        return content

    def _call_responses_api(self, messages: List[Dict], response_format: Optional[Dict] = None, cancel_event: Optional[threading.Event] = None) -> str:
        """Make OpenAI Responses API call."""
        url = "https://api.openai.com/v1/responses"
        headers = {
            "Content-Type": "application/json",
            "Authorization": f"Bearer {self.api_key}"
        }

        # Convert messages to input format
        # If single user message, use string; otherwise use messages array
        if len(messages) == 2 and messages[0]['role'] == 'system' and messages[1]['role'] == 'user':
            input_data = messages  # Keep as array for system + user
        elif len(messages) == 1 and messages[0]['role'] == 'user':
            input_data = messages[0]['content']  # Simple string for single user message
        else:
            input_data = messages  # Keep complex message arrays

        payload = {
            "model": self.config.get('model', 'gpt-4o'),
            "input": input_data,
            "max_output_tokens": self.config.get('max_completion_tokens', 100000)
        }

        # Convert response_format to Responses API format
        if response_format and response_format.get('type') == 'json_schema':
            json_schema_config = response_format.get('json_schema', {})
            payload["text"] = {
                "format": {
                    "type": "json_schema",
                    "name": json_schema_config.get('name', 'response_schema'),
                    "schema": json_schema_config.get('schema', {}),
                    "strict": json_schema_config.get('strict', True)
                }
            }

        # Debug log
        self._log_request(url, payload, messages, response_format, api_type="Responses")

        # Make request with timer
        stop_timer = threading.Event()
        timer_thread = threading.Thread(target=timer_worker, args=(stop_timer, self.logger))
        timer_thread.daemon = True

        try:
            timer_thread.start()
            response = requests.post(url, headers=headers, json=payload, timeout=self.timeout)
        except requests.exceptions.Timeout:
            stop_timer.set()
            timer_thread.join()
            print("\r" + " " * 50 + "\r", end="", flush=True)
            print()
            self.logger.error(f"Responses API request timed out after {self.timeout[1]} seconds")
            self.logger.error("Possible causes:")
            self.logger.error(f"  1. Model '{self.config.get('model')}' may not support Responses API")
            self.logger.error("     Try using 'gpt-4o' or 'gpt-4o-mini' instead")
            self.logger.error("  2. Request format may be incorrect")
            self.logger.error("  3. API endpoint may be experiencing issues")
            self.logger.error("Suggestion: Set use_responses_api=false in ai_config.json to use Chat Completions")
            raise
        finally:
            stop_timer.set()
            timer_thread.join()
            print("\r" + " " * 50 + "\r", end="", flush=True)
            print()

        if response.status_code != 200:
            self.logger.error(f"API Error Response ({response.status_code}): {response.text}")
        response.raise_for_status()

        result = response.json()
        self._log_response(result, api_type="Responses")

        # Extract content from Responses API format
        output = result.get('output', [])
        if not output:
            raise ValueError("No output in API response")

        # Get first message from output array
        first_output = output[0]
        if first_output.get('type') != 'message':
            raise ValueError(f"Unexpected output type: {first_output.get('type')}")

        content_blocks = first_output.get('content', [])
        if not content_blocks:
            raise ValueError("No content in output message")

        # Get text from first content block
        first_content = content_blocks[0]
        if first_content.get('type') == 'output_text':
            content = first_content.get('text', '')
        else:
            raise ValueError(f"Unexpected content type: {first_content.get('type')}")

        if not content:
            raise ValueError("Empty response content")

        return content

    def _log_request(self, url: str, payload: Dict, messages: List[Dict], response_format: Optional[Dict], api_type: str = "Chat Completions"):
        """Log request details."""
        self.logger.debug("="*80)
        self.logger.debug(f"OPENAI {api_type.upper()} API REQUEST:")
        self.logger.debug("="*80)
        self.logger.debug(f"URL: {url}")
        self.logger.debug(f"Model: {payload['model']}")

        # Different APIs use different field names for max tokens
        if 'max_completion_tokens' in payload:
            self.logger.debug(f"Max Completion Tokens: {payload['max_completion_tokens']}")
        elif 'max_output_tokens' in payload:
            self.logger.debug(f"Max Output Tokens: {payload['max_output_tokens']}")

        if response_format:
            self.logger.debug(f"\nResponse Format Schema:")
            self.logger.debug(json.dumps(response_format, indent=2))
        self.logger.debug("\nMessages:")
        for i, msg in enumerate(messages):
            self.logger.debug(f"\n--- Message {i+1} ({msg['role']}) ---")
            self.logger.debug(msg['content'])
        self.logger.debug("\n" + "="*80)

    def _log_response(self, result: Dict, api_type: str = "Chat Completions"):
        """Log response details."""
        self.logger.debug("="*80)
        self.logger.debug(f"OPENAI {api_type.upper()} API RESPONSE:")
        self.logger.debug("="*80)

        # Extract and format the actual response content
        choices = result.get('choices', [])
        if choices:
            content = choices[0].get('message', {}).get('content', '')
            # Try to format as indented JSON if possible
            try:
                parsed_json = json.loads(content)
                formatted_response = json.dumps(parsed_json, indent=2)
                self.logger.debug("API Response:\n" + formatted_response)
            except (json.JSONDecodeError, TypeError):
                # Not JSON, log as-is
                self.logger.debug(f"API Response: {content}")

        # Log token usage separately for clarity
        if 'usage' in result:
            usage = result['usage']
            self.logger.debug("\nToken Usage:")
            self.logger.debug(json.dumps(usage, indent=2))

        self.logger.debug("="*80)

class ClaudeProvider(AIProvider):
    """Anthropic Claude API provider implementation."""

    def __init__(self, config: Dict, logger: logging.Logger):
        super().__init__(config, logger)

        # Debug log AI config (without API key)
        if self.logger:
            config_display = {k: v for k, v in self.config.items() if 'key' not in k.lower()}
            self.logger.debug(f"AI Config: {json.dumps(config_display, indent=2)}")
            self.logger.debug(f"Model: {self.config.get('model', 'not specified')}")

        # Parse timeout configuration
        timeout_config = self.config.get('timeout', {'connect': 30, 'read': 300})
        if isinstance(timeout_config, dict):
            self.timeout = (
                timeout_config.get('connect', 30),
                timeout_config.get('read', 300)
            )
        else:
            # Fallback to default if invalid format
            self.timeout = (30, 300)

    def _load_api_key(self) -> str:
        """Load Claude API key from file."""
        api_key_file = self.config.get('api_key_file', 'CLAUDE_API_KEY.txt')
        try:
            with open(api_key_file, 'r', encoding='utf-8') as f:
                return f.read().strip()
        except FileNotFoundError:
            self.logger.error(f"API key file not found: {api_key_file}")
            raise

    def get_provider_name(self) -> str:
        return "Claude (Anthropic)"

    def call_api(self, messages: List[Dict], response_format: Optional[Dict] = None, cancel_event: Optional[threading.Event] = None) -> str:
        """Make Claude API call."""
        url = "https://api.anthropic.com/v1/messages"
        headers = {
            "Content-Type": "application/json",
            "x-api-key": self.api_key,
            "anthropic-version": "2023-06-01"
        }

        # Convert OpenAI-style messages to Claude format
        system_message = None
        claude_messages = []
        for msg in messages:
            if msg['role'] == 'system':
                system_message = msg['content']
            else:
                claude_messages.append({
                    "role": msg['role'],
                    "content": msg['content']
                })

        payload = {
            "model": self.config.get('model', 'claude-sonnet-4-5-20250929'),
            "max_tokens": self.config.get('max_completion_tokens', 100000),
            "messages": claude_messages
        }

        if system_message:
            payload["system"] = system_message

        # Debug log
        self._log_request(url, payload, messages, response_format)

        # Make request with timer and interrupt handling
        stop_timer = threading.Event()
        timer_thread = threading.Thread(target=timer_worker, args=(stop_timer, self.logger))
        timer_thread.daemon = True
        timer_thread.start()

        # Run request in separate thread so we can check for interrupts
        response_container = {'response': None, 'error': None}
        request_complete = threading.Event()

        def make_request():
            try:
                response_container['response'] = requests.post(url, headers=headers, json=payload, timeout=self.timeout)
            except Exception as e:
                response_container['error'] = e
            finally:
                request_complete.set()

        request_thread = threading.Thread(target=make_request)
        request_thread.daemon = True
        request_thread.start()

        # Poll for completion or keyboard interrupt
        try:
            while not request_complete.is_set():
                request_complete.wait(timeout=0.1)  # Check every 100ms
        except KeyboardInterrupt:
            # User pressed Ctrl+C - cancel the workflow
            self.logger.warning("\n\n⚠️  API call cancelled by user (Ctrl+C)")
            stop_timer.set()
            timer_thread.join()
            print("\r" + " " * 50 + "\r", end="", flush=True)
            print()
            raise
        finally:
            stop_timer.set()
            timer_thread.join()
            print("\r" + " " * 50 + "\r", end="", flush=True)
            print()

        # Check if request had an error
        if response_container['error']:
            raise response_container['error']

        response = response_container['response']

        if response.status_code != 200:
            self.logger.error(f"API Error Response: {response.text}")
        response.raise_for_status()

        result = response.json()
        self._log_response(result)

        # Extract content
        content_blocks = result.get('content', [])
        if not content_blocks:
            raise ValueError("No content in API response")

        # Get text from first content block
        content = content_blocks[0].get('text', '')
        if not content:
            raise ValueError("Empty response content")

        return content

    def _log_request(self, url: str, payload: Dict, messages: List[Dict], response_format: Optional[Dict]):
        """Log request details."""
        self.logger.debug("="*80)
        self.logger.debug("CLAUDE API REQUEST:")
        self.logger.debug("="*80)
        self.logger.debug(f"URL: {url}")
        self.logger.debug(f"Model: {payload['model']}")
        self.logger.debug(f"Max Tokens: {payload['max_tokens']}")
        if response_format:
            self.logger.debug(f"\nResponse Format Schema (Note: Claude doesn't support strict schemas):")
            self.logger.debug(json.dumps(response_format, indent=2))
        self.logger.debug("\nMessages:")
        for i, msg in enumerate(messages):
            self.logger.debug(f"\n--- Message {i+1} ({msg['role']}) ---")
            self.logger.debug(msg['content'])
        self.logger.debug("\n" + "="*80)

    def _log_response(self, result: Dict):
        """Log response details."""
        self.logger.debug("="*80)
        self.logger.debug("CLAUDE API RESPONSE:")
        self.logger.debug("="*80)

        # Extract and format the actual response content
        if 'content' in result and result['content']:
            content_text = result['content'][0].get('text', '')
            # Try to format as indented JSON if possible
            try:
                parsed_json = json.loads(content_text)
                formatted_response = json.dumps(parsed_json, indent=2)
                self.logger.debug("API Response:\n" + formatted_response)
            except (json.JSONDecodeError, TypeError):
                # Not JSON, log as-is
                self.logger.debug(f"API Response: {content_text}")

        # Log token usage separately for clarity
        if 'usage' in result:
            usage = result['usage']
            self.logger.debug("\nToken Usage:")
            self.logger.debug(json.dumps(usage, indent=2))

        self.logger.debug("="*80)

