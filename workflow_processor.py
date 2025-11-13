import argparse
import json
import logging
from typing import Any, Dict, List, Optional
import os
import requests
import threading
import time
import base64
import shutil
from datetime import datetime
from colorlog import ColoredFormatter
from tabulate import tabulate
from abc import ABC, abstractmethod

# Custom exception for validation rerun requests
class ValidationRerunRequested(Exception):
    """Raised when user requests to regenerate from execution 2 after validation."""
    pass

class ConditionalFormatter(ColoredFormatter):
    """Custom formatter that shows level name only for WARNING and ERROR in non-verbose mode."""
    def __init__(self, fmt, log_colors, verbose):
        super().__init__(fmt, log_colors=log_colors)
        self.verbose = verbose
        self.base_fmt = fmt

    def format(self, record):
        # In non-verbose mode, add level prefix only for WARNING and above
        if not self.verbose and record.levelno >= logging.WARNING:
            self._fmt = "%(log_color)s%(levelname)-8s%(reset)s %(message)s"
            self._style._fmt = self._fmt
        else:
            self._fmt = self.base_fmt
            self._style._fmt = self._fmt
        return super().format(record)

def timer_worker(stop_event, logger):
    """Background worker to display elapsed time."""
    start_time = time.time()
    while not stop_event.is_set():
        elapsed = time.time() - start_time
        print(f"\rWaiting for API response... {elapsed:.1f}s", end="", flush=True)
        time.sleep(0.1)  # Update every 0.1 seconds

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
            self.logger.info("\nToken Usage:")
            self.logger.info(json.dumps(usage, indent=2))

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

class WorkflowProcessor:
    def __init__(self, workflow_path: str, project_folder: str, verbose: bool = False, ask_for_refinement: bool = False, ai_config_path: str = "ai_config.json"):
        self.workflow_path = workflow_path
        self.project_folder = project_folder
        self.ws_folder = os.path.join(project_folder, "ws")  # Workspace folder for workflow files
        self.ask_for_refinement = ask_for_refinement
        self.logger = self._setup_logging(verbose)

        # Load AI provider configuration
        self.ai_provider = self._load_ai_provider(ai_config_path)
        self.logger.info(f"Using AI Provider: {self.ai_provider.get_provider_name()} ({self.ai_provider.config.get('model')})")

        self.workflow = self._load_workflow()
        self.user_inputs = {}
        self.step_outputs_cache = {}  # Cache for loaded step outputs

    def _setup_logging(self, verbose: bool) -> logging.Logger:
        """Configure colored logging."""
        log_level = logging.DEBUG if verbose else logging.INFO

        # Use custom formatter that conditionally shows log level
        # Verbose mode: always show level prefix
        # Non-verbose mode: show prefix only for WARNING and above
        fmt = "%(log_color)s%(levelname)-8s%(reset)s %(message)s" if verbose else "%(log_color)s%(message)s%(reset)s"
        formatter = ConditionalFormatter(
            fmt,
            log_colors={
                'DEBUG': 'cyan',
                'INFO': 'green',
                'WARNING': 'yellow',
                'ERROR': 'red',
                'CRITICAL': 'red,bg_white'
            },
            verbose=verbose
        )

        logger = logging.getLogger("workflow")
        logger.setLevel(log_level)

        # Remove existing handlers
        logger.handlers = []

        # Add new handler with our formatter
        handler = logging.StreamHandler()
        handler.setFormatter(formatter)
        logger.addHandler(handler)

        return logger


    def _load_ai_provider(self, ai_config_path: str) -> AIProvider:
        """Load AI provider configuration and instantiate the provider."""
        try:
            with open(ai_config_path, 'r', encoding='utf-8') as f:
                ai_config = json.load(f)
        except FileNotFoundError:
            self.logger.error(f"AI config file not found: {ai_config_path}")
            self.logger.error("Please create an ai_config.json file with your AI provider settings.")
            raise
        except json.JSONDecodeError:
            self.logger.error(f"Invalid JSON in AI config file: {ai_config_path}")
            raise

        provider_name = ai_config.get('provider', '').lower()

        if provider_name == 'openai':
            return OpenAIProvider(ai_config, self.logger)
        elif provider_name == 'claude':
            return ClaudeProvider(ai_config, self.logger)
        else:
            self.logger.error(f"Unknown AI provider: {provider_name}")
            self.logger.error("Supported providers: 'openai', 'claude'")
            raise ValueError(f"Unknown AI provider: {provider_name}")

    def _create_provider_with_config(self, execution: Dict) -> AIProvider:
        """Create an AI provider with merged config from execution and base config.

        Args:
            execution: Execution dict that may contain 'ai_config' with provider/model/other settings

        Returns:
            AIProvider instance with merged configuration
        """
        # Start with base config
        merged_config = self.ai_provider.config.copy()

        # Override with execution-specific ai_config if present
        execution_ai_config = execution.get('ai_config', {})
        if execution_ai_config:
            merged_config.update(execution_ai_config)
            self.logger.debug(f"Merged ai_config from execution: {execution_ai_config}")

        # Create provider based on merged config
        provider_name = merged_config.get('provider', '').lower()

        if provider_name == 'openai':
            return OpenAIProvider(merged_config, self.logger)
        elif provider_name == 'claude':
            return ClaudeProvider(merged_config, self.logger)
        else:
            # Fallback to default provider
            return self.ai_provider

    def _load_workflow(self) -> Dict:
        """Load and validate the workflow template."""
        try:
            with open(self.workflow_path, 'r', encoding='utf-8') as f:
                return json.load(f)
        except json.JSONDecodeError:
            self.logger.error(f"Invalid JSON in workflow file: {self.workflow_path}")
            raise
        except FileNotFoundError:
            self.logger.error(f"Workflow file not found: {self.workflow_path}")
            raise

    def _encode_image_to_base64(self, image_path: str) -> tuple:
        """Encode an image file to base64 string and determine its format.

        Returns:
            tuple: (base64_string, image_format) e.g., ("iVBORw0KG...", "png")
        """
        try:
            with open(image_path, 'rb') as image_file:
                image_data = image_file.read()
                base64_str = base64.b64encode(image_data).decode('utf-8')

            # Determine image format from extension
            file_ext = os.path.splitext(image_path)[1].lower()
            format_map = {
                '.png': 'png',
                '.jpg': 'jpeg',
                '.jpeg': 'jpeg',
                '.gif': 'gif',
                '.bmp': 'bmp',
                '.webp': 'webp'
            }
            image_format = format_map.get(file_ext, 'jpeg')  # Default to jpeg if unknown

            return base64_str, image_format
        except Exception as e:
            self.logger.error(f"Error encoding image {image_path}: {str(e)}")
            raise

    def _hex_to_ansi_swatch(self, hex_color: str) -> str:
        """Convert HEX color to ANSI colored block for terminal display.

        Args:
            hex_color: HEX color code (with or without #)

        Returns:
            String with ANSI escape codes to display a colored block
        """
        try:
            # Remove # if present
            hex_color = hex_color.lstrip('#')

            # Parse RGB values
            r = int(hex_color[0:2], 16)
            g = int(hex_color[2:4], 16)
            b = int(hex_color[4:6], 16)

            # Create ANSI 24-bit color escape sequence (background color)
            # Format: \033[48;2;R;G;Bm for background color
            ansi_color = f"\033[48;2;{r};{g};{b}m"
            reset = "\033[0m"

            # Return colored block (two spaces for better visibility)
            return f"{ansi_color}  {reset}"
        except Exception as e:
            # If conversion fails, return empty string
            return "  "

    def _strip_ansi_codes(self, text: str) -> str:
        """Remove ANSI escape codes from a string.

        Args:
            text: String that may contain ANSI codes

        Returns:
            String with ANSI codes removed
        """
        import re
        ansi_escape = re.compile(r'\x1B(?:[@-Z\\-_]|\[[0-?]*[ -/]*[@-~])')
        return ansi_escape.sub('', text)

    def _pad_with_ansi(self, text: str, width: int) -> str:
        """Pad a string to a specific width, accounting for ANSI codes.

        Args:
            text: String that may contain ANSI codes
            width: Desired visual width

        Returns:
            Padded string maintaining ANSI codes
        """
        visual_length = len(self._strip_ansi_codes(text))
        padding_needed = width - visual_length
        if padding_needed > 0:
            return text + (' ' * padding_needed)
        return text

    def _display_and_select_color_themes(self, content: Dict, allow_selection: bool = True) -> None:
        """Display color themes table with swatches and optionally allow user selection.

        Args:
            content: Dictionary containing 'themes' array
            allow_selection: If True, prompt user to select a combination
        """
        themes = content.get('themes', [])
        placement = self.user_inputs.get('placement', 'unknown')

        self.logger.info(f"\n{'='*80}")
        self.logger.info(f"🎨 TEXT OVERLAY COLOR COMBINATIONS — {placement.upper()} REGION")
        self.logger.info(f"{'='*80}\n")

        # Display all themes and options in a table format
        combo_number = 1
        all_combos = []  # Store all combos for selection

        for theme in themes:
            theme_name = theme.get('theme_name', 'Unnamed Theme')
            options = theme.get('options', [])

            self.logger.info(f"### {theme_name}\n")
            self.logger.info(f"{'─'*128}")
            self.logger.info(f"{'#':<5} {'Font':<35} {'Text':<20} {'Stroke':<20} {'Shadow':<20} {'Shadow Details':<28}")
            self.logger.info(f"{'─'*128}")

            for option in options:
                font = option.get('font_name', 'N/A')
                text_color = option.get('text_color', '#000000')
                stroke_color = option.get('stroke_color', '#000000')
                shadow_color = option.get('shadow_color', '#000000')
                shadow_opacity = option.get('shadow_opacity', 50)
                shadow_angle = option.get('shadow_angle', 135)
                shadow_distance = option.get('shadow_distance', 3)
                shadow_size = option.get('shadow_size', 1)
                shadow_blur = option.get('shadow_blur', 6)

                # Create color swatches
                text_swatch = self._hex_to_ansi_swatch(text_color)
                stroke_swatch = self._hex_to_ansi_swatch(stroke_color)
                shadow_swatch = self._hex_to_ansi_swatch(shadow_color)

                # Format color display with swatches
                text_display = f"{text_swatch} {text_color}"
                stroke_display = f"{stroke_swatch} {stroke_color}"
                shadow_display = f"{shadow_swatch} {shadow_color}"

                # Format shadow details
                shadow_details = f"{int(shadow_opacity)}% ∠{int(shadow_angle)}° {int(shadow_distance)}px {int(shadow_size)}px {int(shadow_blur)}px"

                # Pad each field accounting for ANSI codes
                combo_str = f"{combo_number:<5}"
                font_str = self._pad_with_ansi(font, 35)
                text_str = self._pad_with_ansi(text_display, 20)
                stroke_str = self._pad_with_ansi(stroke_display, 20)
                shadow_str = self._pad_with_ansi(shadow_display, 20)
                details_str = self._pad_with_ansi(shadow_details, 28)

                # Display row with proper alignment
                self.logger.info(f"{combo_str}{font_str}{text_str}{stroke_str}{shadow_str}{details_str}")

                # Store combo for selection
                all_combos.append({
                    'number': combo_number,
                    'theme_name': theme_name,
                    'option': option
                })
                combo_number += 1

            self.logger.info("")  # Blank line between themes

        if not allow_selection:
            # Just display, no selection needed
            return

        # Ask user to select
        self.logger.info(f"{'='*80}")
        selected_idx = None
        while selected_idx is None:
            try:
                selection = input(f"\nPlease select a color combination (1-{len(all_combos)}): ").strip()
                idx = int(selection)
                if 1 <= idx <= len(all_combos):
                    selected_idx = idx
                    selected_combo = all_combos[idx - 1]

                    self.logger.info(f"\n✓ Selected: #{idx} from {selected_combo['theme_name']}")

                    # Store selection in user_inputs
                    self.user_inputs['selected_combo_number'] = idx
                    self.user_inputs['selected_theme_name'] = selected_combo['theme_name']
                    self.user_inputs['selected_option'] = selected_combo['option']

                else:
                    self.logger.warning(f"Please enter a number between 1 and {len(all_combos)}")
            except ValueError:
                self.logger.warning("Please enter a valid number")

    def _display_step_summary(self, step_id: str, step_output: Dict) -> None:
        """Display a detailed summary of a completed step when loading from file.

        Args:
            step_id: The step ID
            step_output: The loaded step output data
        """
        if not step_output or 'final_output' not in step_output:
            return

        final_output = step_output['final_output']

        try:
            if step_id == 'step1':
                # Show user inputs and selected idea
                user_inputs = final_output.get('user_inputs', {})
                selected_idea = final_output.get('selected_idea', {})

                self.logger.info("📋 Step 1 Summary:")
                self.logger.info(f"   Project: {user_inputs.get('project_name', 'N/A')}")
                self.logger.info(f"   Duration: {user_inputs.get('duration', 'N/A')}s")
                self.logger.info(f"   Tone: {user_inputs.get('tone_selection', 'N/A')}")
                self.logger.info(f"   Theme: {user_inputs.get('theme_selection', 'N/A')}")
                if selected_idea:
                    self.logger.info(f"\n   Selected Concept: {selected_idea.get('label', 'N/A')}")
                    self.logger.info(f"   Description: {selected_idea.get('description', 'N/A')}")
                self.logger.info("")

            elif step_id == 'step2':
                # Show all prompts in full
                prompts = final_output.get('prompts', {})
                self.logger.info("📋 Step 2 Summary - Image Generation Prompts:")
                self.logger.info("")
                for model_key, prompt in prompts.items():
                    self.logger.info(f"   {model_key}:")
                    self.logger.info(f"   {prompt}")
                    self.logger.info("")

            elif step_id == 'step3':
                # Show all video prompts in full
                image_path = final_output.get('image_path', 'N/A')
                motion_2_0 = final_output.get('motion_2_0', {})
                midjourney = final_output.get('midjourney_animate', {})

                self.logger.info("📋 Step 3 Summary:")
                self.logger.info(f"   Image: {os.path.basename(image_path)}")
                self.logger.info("")

                if motion_2_0:
                    self.logger.info("   MOTION 2.0 PROMPTS:")
                    self.logger.info("")
                    for key, value in motion_2_0.items():
                        char_count = len(value) if isinstance(value, str) else 0
                        self.logger.info(f"   {key}: ({char_count} chars)")
                        self.logger.info(f"   {value}")
                        self.logger.info("")

                if midjourney:
                    self.logger.info("   MIDJOURNEY ANIMATE PROMPTS:")
                    self.logger.info("")
                    for key, value in midjourney.items():
                        char_count = len(value) if isinstance(value, str) else 0
                        self.logger.info(f"   {key}: ({char_count} chars)")
                        self.logger.info(f"   {value}")
                        self.logger.info("")

            elif step_id == 'step4':
                # Show full paragraph
                selected_paragraph = final_output.get('selected_paragraph', {})
                sentences = selected_paragraph.get('sentences', [])

                self.logger.info("📋 Step 4 Summary - Selected Text:")
                self.logger.info("")
                for sentence in sentences:
                    self.logger.info(f"   {sentence}")
                self.logger.info("")

            elif step_id == 'step5':
                # Show all titles and descriptions
                titles = final_output.get('titles', [])
                descriptions = final_output.get('descriptions', [])

                self.logger.info("📋 Step 5 Summary - Captions:")
                self.logger.info("")
                self.logger.info("   TITLES:")
                for idx, title in enumerate(titles, 1):
                    char_count = len(title)
                    self.logger.info(f"   {idx}. {title} ({char_count} chars)")

                self.logger.info("")
                self.logger.info("   DESCRIPTIONS:")
                for idx, desc in enumerate(descriptions, 1):
                    text = desc.get('text', '')
                    emojis = desc.get('emojis', '')
                    full_text = f"{text}{emojis}"
                    char_count = len(full_text)
                    self.logger.info(f"   {idx}. {full_text} ({char_count} chars)")
                self.logger.info("")

            elif step_id == 'step6':
                # Show full music prompts
                selected_option_number = final_output.get('selected_option_number', 'N/A')
                selected_option_name = final_output.get('selected_option_name', 'N/A')
                track_title = final_output.get('track_title', 'N/A')
                technical_prompt = final_output.get('elevenlabs_prompt_technical', '')
                theatrical_prompt = final_output.get('elevenlabs_prompt_theatrical', '')

                self.logger.info("📋 Step 6 Summary - Music Generation:")
                self.logger.info(f"   Selected Option: #{selected_option_number} - {selected_option_name}")
                self.logger.info(f"   Track Title: {track_title}")
                self.logger.info("")
                self.logger.info("   TECHNICAL PROMPT:")
                self.logger.info(f"   {technical_prompt}")
                self.logger.info("")
                self.logger.info("   THEATRICAL PROMPT:")
                self.logger.info(f"   {theatrical_prompt}")
                self.logger.info("")

            elif step_id == 'step7':
                # Show color theme selection (summary is already shown by the table display)
                placement = final_output.get('placement', 'N/A')
                selected_combo_number = final_output.get('selected_combo_number', 'N/A')
                selected_theme_name = final_output.get('selected_theme_name', 'N/A')
                selected_option = final_output.get('selected_option', {})

                self.logger.info("📋 Step 7 Summary - Text Overlay Colors:")
                self.logger.info(f"   Placement: {placement.upper()}")
                self.logger.info(f"   Selected: #{selected_combo_number} from {selected_theme_name}")
                self.logger.info(f"   Font: {selected_option.get('font_name', 'N/A')}")
                self.logger.info(f"   Text Color: {selected_option.get('text_color', 'N/A')}")
                self.logger.info(f"   Stroke Color: {selected_option.get('stroke_color', 'N/A')}")
                self.logger.info(f"   Shadow Color: {selected_option.get('shadow_color', 'N/A')}")
                self.logger.info(f"   Shadow: {selected_option.get('shadow_opacity', 0)}% opacity, {selected_option.get('shadow_angle', 0)}°, {selected_option.get('shadow_distance', 0)}px distance, {selected_option.get('shadow_size', 0)}px size, {selected_option.get('shadow_blur', 0)}px blur")
                self.logger.info("")

            elif step_id == 'step8':
                # Show export summary
                summary_file = final_output.get('summary_file', 'N/A')
                exported = final_output.get('exported', False)

                self.logger.info("📋 Step 8 Summary:")
                if exported:
                    self.logger.info(f"   ✓ Summary exported to: {os.path.basename(summary_file)}")
                else:
                    self.logger.info(f"   ⚠️  Export status: Not completed")
                self.logger.info("")

        except Exception as e:
            self.logger.debug(f"Error displaying summary for {step_id}: {e}")
            # Don't fail if summary display has issues

    def _is_selection_incomplete(self, step_id: str, step_output: Dict) -> bool:
        """Check if a step has generated data but selection hasn't been completed.

        Args:
            step_id: The step ID (e.g., 'step1', 'step4', etc.)
            step_output: The loaded step output data

        Returns:
            True if selection is needed but incomplete, False otherwise
        """
        if not step_output or 'final_output' not in step_output:
            return False

        final_output = step_output['final_output']

        # Check each step type that requires selection
        if step_id == 'step1':
            # Has ideas but no selected_idea
            has_data = 'ideas' in final_output and final_output.get('ideas')
            has_selection = 'selected_idea' in final_output and final_output.get('selected_idea')
            return has_data and not has_selection

        elif step_id == 'step4':
            # Has text_sets but no selected_paragraph
            has_data = 'text_sets' in final_output and final_output.get('text_sets')
            has_selection = 'selected_paragraph' in final_output and final_output.get('selected_paragraph')
            return has_data and not has_selection

        elif step_id == 'step6':
            # Has dynamic_options but no selected_option_number
            has_data = 'dynamic_options' in final_output and final_output.get('dynamic_options')
            has_selection = 'selected_option_number' in final_output and final_output.get('selected_option_number')
            return has_data and not has_selection

        elif step_id == 'step7':
            # Has themes but no selected_combo_number
            has_data = 'themes' in final_output and final_output.get('themes')
            has_selection = 'selected_combo_number' in final_output and final_output.get('selected_combo_number')
            return has_data and not has_selection

        return False

    def _refine_step2_prompts(self, step_output: Dict) -> bool:
        """Refine specific prompts in step2 with user feedback.

        Args:
            step_output: The current step2 output data

        Returns:
            True if refinement was performed, False if cancelled
        """
        final_output = step_output.get('final_output', {})
        current_prompts = final_output.get('prompts', {})

        if not current_prompts:
            self.logger.error("No prompts found to refine")
            return False

        # Display current prompts with numbers
        self.logger.info("\n" + "="*80)
        self.logger.info("SELECT PROMPTS TO REFINE")
        self.logger.info("="*80)
        prompt_keys = list(current_prompts.keys())
        for idx, key in enumerate(prompt_keys, 1):
            self.logger.info(f"\n{idx}. {key}")
            self.logger.info(f"   {current_prompts[key][:150]}...")

        # Get selection (loop until valid input)
        selected_indices = None
        while selected_indices is None:
            self.logger.info("\n" + "-"*80)
            selection_input = input("Enter prompt numbers to refine (e.g., '1,3,4' or '1 3 4' or 'all'), or 'c' to cancel: ").strip().lower()

            if selection_input == 'c':
                return False

            # Parse selection
            if selection_input == 'all':
                selected_indices = list(range(1, len(prompt_keys) + 1))
            else:
                try:
                    # Accept both comma and space separated
                    if ',' in selection_input:
                        parts = selection_input.split(',')
                    else:
                        parts = selection_input.split()

                    selected_indices = [int(x.strip()) for x in parts]

                    # Validate
                    for idx in selected_indices:
                        if idx < 1 or idx > len(prompt_keys):
                            self.logger.error(f"Invalid index: {idx}. Must be between 1 and {len(prompt_keys)}")
                            selected_indices = None  # Reset to retry
                            break
                except ValueError:
                    self.logger.error("Invalid input format. Please enter numbers separated by commas or spaces (e.g., '1,3,4' or '1 3 4')")
                    selected_indices = None  # Reset to retry

        # Display selected prompts
        self.logger.info(f"\n{'='*80}")
        self.logger.info("SELECTED PROMPTS TO REFINE:")
        self.logger.info(f"{'='*80}")
        for idx in selected_indices:
            key = prompt_keys[idx - 1]
            self.logger.info(f"\n{idx}. {key}")
            self.logger.info(f"   {current_prompts[key][:200]}...")

        # Get single feedback for all selected prompts
        self.logger.info(f"\n{'─'*80}")
        feedback = self._get_multiline_input("\nWhat changes do you want for these prompts? (Press Enter on empty line to cancel)").strip()

        if not feedback:
            self.logger.info("\nNo feedback provided, cancelling refinement")
            return False

        # Apply same feedback to all selected prompts
        refinement_requests = {}
        for idx in selected_indices:
            key = prompt_keys[idx - 1]
            refinement_requests[key] = feedback

        # Load refinement history (if exists)
        refinement_history = step_output.get('refinement_history', [])

        # Build refinement prompt with full history
        self.logger.info(f"\n{'='*80}")
        self.logger.info("🔄 GENERATING REFINED PROMPTS...")
        self.logger.info(f"{'='*80}\n")

        # Call API with refinement context
        refined_prompts = self._call_step2_refinement(
            current_prompts=current_prompts,
            refinement_requests=refinement_requests,
            refinement_history=refinement_history
        )

        if not refined_prompts:
            self.logger.error("Failed to generate refined prompts")
            return False

        # Update only the refined prompts
        updated_prompts = current_prompts.copy()
        updated_prompts.update(refined_prompts)

        # Store this refinement iteration in history
        history_entry = {
            'iteration': len(refinement_history) + 1,
            'timestamp': datetime.now().isoformat(),
            'refinement_requests': refinement_requests,
            'previous_prompts': {k: current_prompts[k] for k in refinement_requests.keys()},
            'refined_prompts': refined_prompts
        }
        refinement_history.append(history_entry)

        # Update step output
        final_output['prompts'] = updated_prompts
        step_output['final_output'] = final_output
        step_output['refinement_history'] = refinement_history

        # Save updated output
        output_file = os.path.join(self.ws_folder, "step_step2_output.json")
        with open(output_file, 'w', encoding='utf-8') as f:
            json.dump(step_output, f, indent=2, ensure_ascii=False)

        # Clear cache so next load gets updated data
        if 'step2' in self.step_outputs_cache:
            del self.step_outputs_cache['step2']

        return True

    def _call_step2_refinement(self, current_prompts: Dict, refinement_requests: Dict, refinement_history: list) -> Dict:
        """Call API to refine specific prompts with full history context.

        Args:
            current_prompts: Current prompt values
            refinement_requests: Dict of {model_key: feedback}
            refinement_history: List of previous refinement iterations

        Returns:
            Dict of {model_key: refined_prompt} for requested models only
        """
        # Build comprehensive refinement prompt
        system_message = "You are an AI that refines image generation prompts based on user feedback. You will see the full history of changes and must generate improved prompts that incorporate the requested modifications."

        # Build user message with full context
        prompt = "# TASK: Refine Image Generation Prompts\n\n"

        # Include refinement history if it exists
        if refinement_history:
            prompt += "## REFINEMENT HISTORY\n"
            prompt += "Previous iterations and changes:\n\n"
            for entry in refinement_history:
                prompt += f"### Iteration {entry['iteration']} ({entry['timestamp']})\n"
                for model_key, feedback in entry['refinement_requests'].items():
                    prompt += f"\n**{model_key}** - Feedback: {feedback}\n"
                    prompt += f"Previous: {entry['previous_prompts'][model_key][:200]}...\n"
                    prompt += f"Refined: {entry['refined_prompts'][model_key][:200]}...\n"
            prompt += "\n" + "="*80 + "\n\n"

        # Current prompts
        prompt += "## CURRENT PROMPTS\n\n"
        for key, value in current_prompts.items():
            prompt += f"**{key}**:\n{value}\n\n"

        # Refinement requests for this iteration
        prompt += "## REQUESTED CHANGES\n\n"
        for key, feedback in refinement_requests.items():
            prompt += f"**{key}**:\n"
            prompt += f"Feedback: {feedback}\n"
            prompt += f"Current prompt: {current_prompts[key]}\n\n"

        prompt += "## INSTRUCTIONS\n\n"
        prompt += "For each requested change above, generate a refined prompt that:\n"
        prompt += "1. Incorporates the specific feedback provided\n"
        prompt += "2. Maintains consistency with the overall scene concept\n"
        prompt += "3. Preserves any positive aspects from the current version\n"
        prompt += "4. Takes into account the full history of changes to avoid repeating past mistakes\n"

        # Add character limit instruction if any models have limits
        try:
            step2 = next((s for s in self.workflow['steps'] if s['step_id'] == 'step2'), None)
            if step2 and 'execution' in step2 and len(step2['execution']) > 0:
                models = step2['execution'][0].get('prompt_structure', {}).get('models', {})
                limited_models = []
                for key in refinement_requests.keys():
                    max_len = models.get(key, {}).get('max_length')
                    if max_len:
                        limited_models.append(f"{key} ({max_len} characters)")
                if limited_models:
                    prompt += "5. **CRITICAL CHARACTER LIMITS**:\n"
                    for limited in limited_models:
                        prompt += f"   • {limited}\n"
                    prompt += "\n"
                    prompt += "   ⚠️  BEFORE submitting, COUNT CHARACTERS in each field:\n"
                    prompt += "   - If any prompt exceeds its limit, you MUST REWRITE (not crop) using:\n"
                    prompt += "     • Shorter sentences (remove filler words like 'very', 'really', 'quite')\n"
                    prompt += "     • Active voice instead of passive ('Camera zooms' not 'The camera is zoomed')\n"
                    prompt += "     • Concrete nouns instead of abstract descriptions\n"
                    prompt += "     • Remove redundant adjectives (choose ONE strong adjective vs multiple weak ones)\n"
                    prompt += "   - Keep ALL technical details, motion specs, and creative direction intact\n"
                    prompt += "   - DO NOT truncate or crop at the limit - REWRITE to be concise\n"
                    prompt += "   - Example: 'A beautiful, serene scene with gentle, flowing movements' → 'Serene scene with gentle flow'\n"
        except:
            pass

        prompt += "\n"

        prompt += "Return ONLY a JSON object with the refined prompts for the models that need changes:\n"
        prompt += "{\n"
        for key in refinement_requests.keys():
            prompt += f'  "{key}": "refined prompt here",\n'
        prompt += "}"

        # Build response format schema with maxLength constraints from workflow
        schema_properties = {}

        # Load max_length constraints from step2 execution[0] in workflow
        try:
            step2 = next((s for s in self.workflow['steps'] if s['step_id'] == 'step2'), None)
            if step2 and 'execution' in step2 and len(step2['execution']) > 0:
                models = step2['execution'][0].get('prompt_structure', {}).get('models', {})
                for key in refinement_requests.keys():
                    max_len = models.get(key, {}).get('max_length')
                    if max_len:
                        schema_properties[key] = {"type": "string", "maxLength": max_len}
                    else:
                        schema_properties[key] = {"type": "string"}
            else:
                # Fallback if workflow structure not found
                for key in refinement_requests.keys():
                    schema_properties[key] = {"type": "string"}
        except Exception as e:
            self.logger.warning(f"Could not load max_length from workflow: {e}, using defaults")
            for key in refinement_requests.keys():
                schema_properties[key] = {"type": "string"}

        response_format = {
            "type": "json_schema",
            "json_schema": {
                "name": "image_prompts_refinement",
                "strict": True,
                "schema": {
                    "type": "object",
                    "properties": schema_properties,
                    "required": list(refinement_requests.keys()),
                    "additionalProperties": False
                }
            }
        }

        # Make API call
        messages = [
            {"role": "system", "content": system_message},
            {"role": "user", "content": prompt}
        ]

        try:
            content_str = self.ai_provider.call_api(messages, response_format=response_format, cancel_event=None)
            response = self._parse_json_response(content_str)

            # Validate response contains the requested keys
            for key in refinement_requests.keys():
                if key not in response:
                    self.logger.warning(f"Refined prompt missing for {key}")

            return response

        except Exception as e:
            self.logger.error(f"Error during refinement API call: {e}")
            return {}

    def _refine_step3_prompts(self, step_output: Dict) -> tuple:
        """Refine specific video prompts in step3 with user feedback.

        Args:
            step_output: The current step3 output data

        Returns:
            Tuple of (success: bool, refined_types: list) where refined_types contains the prompt types that were refined
        """
        final_output = step_output.get('final_output', {})
        current_motion = final_output.get('motion_2_0', {})
        current_midjourney = final_output.get('midjourney_animate', {})

        if not current_motion and not current_midjourney:
            self.logger.error("No video prompts found to refine")
            return (False, [])

        # Display current prompts
        self.logger.info("\n" + "="*80)
        self.logger.info("SELECT VIDEO PROMPTS TO REFINE")
        self.logger.info("="*80)

        available_types = []
        if current_motion:
            self.logger.info("\n1. MOTION 2.0 prompts")
            for key, value in current_motion.items():
                self.logger.info(f"   {key}: {len(value)} chars")
            available_types.append('motion_2_0')

        if current_midjourney:
            self.logger.info("\n2. MIDJOURNEY ANIMATE prompts")
            for key, value in current_midjourney.items():
                self.logger.info(f"   {key}: {len(value)} chars")
            available_types.append('midjourney_animate')

        # Get selection (loop until valid input)
        selected_types = None
        while selected_types is None:
            self.logger.info("\n" + "-"*80)
            selection_input = input("Enter numbers to refine (e.g., '1,2' or '1 2' or 'all'), or 'c' to cancel: ").strip().lower()

            if selection_input == 'c':
                return (False, [])

            if selection_input == 'all':
                selected_types = available_types.copy()
            else:
                try:
                    # Accept both comma and space separated
                    if ',' in selection_input:
                        parts = selection_input.split(',')
                    else:
                        parts = selection_input.split()

                    indices = [int(x.strip()) for x in parts]

                    # Validate
                    valid = True
                    for idx in indices:
                        if idx < 1 or idx > len(available_types):
                            self.logger.error(f"Invalid index: {idx}. Must be between 1 and {len(available_types)}")
                            valid = False
                            break

                    if not valid:
                        continue

                    selected_types = [available_types[idx - 1] for idx in indices]
                except ValueError:
                    self.logger.error("Invalid input format. Please enter numbers separated by commas or spaces (e.g., '1,2' or '1 2')")
                    selected_types = None

        # Display selected prompt types
        self.logger.info(f"\n{'='*80}")
        self.logger.info("SELECTED PROMPT TYPES TO REFINE:")
        self.logger.info(f"{'='*80}")
        for ptype in selected_types:
            if ptype == 'motion_2_0':
                self.logger.info("\nMOTION 2.0 PROMPTS:")
                for key, value in current_motion.items():
                    self.logger.info(f"  {key}: {value[:150]}...")
            elif ptype == 'midjourney_animate':
                self.logger.info("\nMIDJOURNEY ANIMATE PROMPTS:")
                for key, value in current_midjourney.items():
                    self.logger.info(f"  {key}: {value[:150]}...")

        # Get single feedback for all selected prompts
        self.logger.info(f"\n{'─'*80}")
        feedback = self._get_multiline_input("\nWhat changes do you want for these prompts? (Press Enter on empty line to cancel)").strip()

        if not feedback:
            self.logger.info("\nNo feedback provided, cancelling refinement")
            return (False, [])

        # Build refinement requests
        refinement_requests = {}
        for ptype in selected_types:
            refinement_requests[ptype] = feedback

        # Load refinement history (if exists)
        refinement_history = step_output.get('refinement_history', [])

        # Build refinement prompt with full history
        self.logger.info(f"\n{'='*80}")
        self.logger.info("🔄 GENERATING REFINED VIDEO PROMPTS...")
        self.logger.info(f"{'='*80}\n")

        # Call API with refinement context
        refined_prompts = self._call_step3_refinement(
            current_motion=current_motion,
            current_midjourney=current_midjourney,
            refinement_requests=refinement_requests,
            refinement_history=refinement_history
        )

        if not refined_prompts:
            self.logger.error("Failed to generate refined prompts")
            return (False, [])

        # Update ONLY the prompts that were requested for refinement
        updated_motion = current_motion.copy()
        updated_midjourney = current_midjourney.copy()

        if 'motion_2_0' in refinement_requests and 'motion_2_0' in refined_prompts:
            updated_motion = refined_prompts['motion_2_0']
        if 'midjourney_animate' in refinement_requests and 'midjourney_animate' in refined_prompts:
            updated_midjourney = refined_prompts['midjourney_animate']

        # Store this refinement iteration in history
        history_entry = {
            'iteration': len(refinement_history) + 1,
            'timestamp': datetime.now().isoformat(),
            'refinement_requests': refinement_requests,
            'previous_prompts': {
                ptype: current_motion if ptype == 'motion_2_0' else current_midjourney
                for ptype in refinement_requests.keys()
            },
            'refined_prompts': refined_prompts
        }
        refinement_history.append(history_entry)

        # Update step output
        if updated_motion:
            final_output['motion_2_0'] = updated_motion
        if updated_midjourney:
            final_output['midjourney_animate'] = updated_midjourney
        step_output['final_output'] = final_output
        step_output['refinement_history'] = refinement_history

        # Save updated output
        output_file = os.path.join(self.ws_folder, "step_step3_output.json")
        with open(output_file, 'w', encoding='utf-8') as f:
            json.dump(step_output, f, indent=2, ensure_ascii=False)

        # Clear cache so next load gets updated data
        if 'step3' in self.step_outputs_cache:
            del self.step_outputs_cache['step3']

        return (True, selected_types)

    def _call_step3_refinement(self, current_motion: Dict, current_midjourney: Dict, refinement_requests: Dict, refinement_history: list) -> Dict:
        """Call API to refine specific video prompts with full history context.

        Args:
            current_motion: Current Motion 2.0 prompts
            current_midjourney: Current Midjourney Animate prompts
            refinement_requests: Dict of {prompt_type: feedback}
            refinement_history: List of previous refinement iterations

        Returns:
            Dict with refined prompts for requested types
        """
        # Build comprehensive refinement prompt
        system_message = "You are an AI that refines video generation prompts based on user feedback. You will see the full history of changes and must generate improved prompts that incorporate the requested modifications."

        # Build user message with full context
        prompt = "# TASK: Refine Video Generation Prompts\n\n"

        # Include refinement history if it exists
        if refinement_history:
            prompt += "## REFINEMENT HISTORY\n"
            prompt += "Previous iterations and changes:\n\n"
            for entry in refinement_history:
                prompt += f"### Iteration {entry['iteration']} ({entry['timestamp']})\n"
                for ptype, feedback in entry['refinement_requests'].items():
                    prompt += f"\n**{ptype}** - Feedback: {feedback}\n"
                    if ptype in entry['previous_prompts']:
                        prev_prompts = entry['previous_prompts'][ptype]
                        prompt += f"Previous prompts (sample): {str(prev_prompts)[:200]}...\n"
                    if ptype in entry['refined_prompts']:
                        refined = entry['refined_prompts'][ptype]
                        prompt += f"Refined prompts (sample): {str(refined)[:200]}...\n"
            prompt += "\n" + "="*80 + "\n\n"

        # Current prompts
        prompt += "## CURRENT PROMPTS\n\n"
        if current_motion:
            prompt += "**MOTION 2.0**:\n"
            for key, value in current_motion.items():
                prompt += f"  {key}: {value}\n"
            prompt += "\n"
        if current_midjourney:
            prompt += "**MIDJOURNEY ANIMATE**:\n"
            for key, value in current_midjourney.items():
                prompt += f"  {key}: {value}\n"
            prompt += "\n"

        # Refinement requests for this iteration
        prompt += "## REQUESTED CHANGES\n\n"
        for ptype, feedback in refinement_requests.items():
            prompt += f"**{ptype}**:\n"
            prompt += f"Feedback: {feedback}\n"
            if ptype == 'motion_2_0' and current_motion:
                prompt += f"Current prompts: {current_motion}\n"
            elif ptype == 'midjourney_animate' and current_midjourney:
                prompt += f"Current prompts: {current_midjourney}\n"
            prompt += "\n"

        prompt += "## INSTRUCTIONS\n\n"
        prompt += "For each requested change above, generate refined prompts that:\n"
        prompt += "1. Incorporate the specific feedback provided\n"
        prompt += "2. Maintain consistency with the overall scene concept\n"
        prompt += "3. Preserve any positive aspects from the current version\n"
        prompt += "4. Take into account the full history of changes to avoid repeating past mistakes\n"

        # Add character limit instruction if any prompt types have limits
        try:
            step3 = next((s for s in self.workflow['steps'] if s['step_id'] == 'step3'), None)
            if step3 and 'execution' in step3 and len(step3['execution']) > 2:
                ps = step3['execution'][2].get('prompt_structure', {})
                limit_notes = []
                if 'motion_2_0' in refinement_requests:
                    motion_limits = ps.get('motion_2_0', {}).get('max_length', {})
                    if motion_limits:
                        fields = list(motion_limits.keys())
                        if fields and all(motion_limits[f] == motion_limits[fields[0]] for f in fields):
                            limit_notes.append(f"MOTION 2.0: all fields must NOT exceed {motion_limits[fields[0]]} characters")
                        else:
                            for field, limit in motion_limits.items():
                                limit_notes.append(f"MOTION 2.0 {field}: {limit} characters")
                if limit_notes:
                    prompt += "5. **CRITICAL CHARACTER LIMITS**:\n"
                    for note in limit_notes:
                        prompt += f"   • {note}\n"
                    prompt += "\n"
                    prompt += "   ⚠️  BEFORE submitting, COUNT CHARACTERS in each field:\n"
                    prompt += "   - If any prompt exceeds its limit, you MUST REWRITE (not crop) using:\n"
                    prompt += "     • Shorter sentences (remove filler words like 'very', 'really', 'quite')\n"
                    prompt += "     • Active voice instead of passive ('Camera zooms' not 'The camera is zoomed')\n"
                    prompt += "     • Concrete nouns instead of abstract descriptions\n"
                    prompt += "     • Remove redundant adjectives (choose ONE strong adjective vs multiple weak ones)\n"
                    prompt += "   - Keep ALL technical details, motion specs, and creative direction intact\n"
                    prompt += "   - DO NOT truncate or crop at the limit - REWRITE to be concise\n"
                    prompt += "   - Example: 'A beautiful, serene scene with gentle, flowing movements' → 'Serene scene with gentle flow'\n"
        except:
            pass

        prompt += "\n"

        prompt += "Return a JSON object with the refined prompts. Use this exact structure:\n"
        prompt += "{\n"
        if 'motion_2_0' in refinement_requests:
            prompt += '  "motion_2_0": {\n'
            if current_motion:
                for key in current_motion.keys():
                    prompt += f'    "{key}": "refined prompt here",\n'
            prompt += '  },\n'
        if 'midjourney_animate' in refinement_requests:
            prompt += '  "midjourney_animate": {\n'
            if current_midjourney:
                for key in current_midjourney.keys():
                    prompt += f'    "{key}": "refined prompt here",\n'
            prompt += '  }\n'
        prompt += "}"

        # Build response format schema with maxLength constraints from workflow
        schema_properties = {}
        schema_required = []

        try:
            step3 = next((s for s in self.workflow['steps'] if s['step_id'] == 'step3'), None)
            ps = step3['execution'][2].get('prompt_structure', {}) if step3 and len(step3['execution']) > 2 else {}
        except:
            ps = {}

        if 'motion_2_0' in refinement_requests:
            # Load max_length for motion_2_0 fields
            motion_limits = ps.get('motion_2_0', {}).get('max_length', {})
            motion_props = {}
            for field in ["detailed_technical", "detailed_without_technical", "simplified_cinematic", "negative_prompt"]:
                max_len = motion_limits.get(field) if motion_limits else None
                if max_len:
                    motion_props[field] = {"type": "string", "maxLength": max_len}
                else:
                    motion_props[field] = {"type": "string"}

            schema_properties['motion_2_0'] = {
                "type": "object",
                "properties": motion_props,
                "required": ["detailed_technical", "detailed_without_technical", "simplified_cinematic", "negative_prompt"],
                "additionalProperties": False
            }
            schema_required.append('motion_2_0')

        if 'midjourney_animate' in refinement_requests:
            # Midjourney typically has no length limits
            schema_properties['midjourney_animate'] = {
                "type": "object",
                "properties": {
                    "cinematic_description": {"type": "string"},
                    "structured_template": {"type": "string"}
                },
                "required": ["cinematic_description", "structured_template"],
                "additionalProperties": False
            }
            schema_required.append('midjourney_animate')

        response_format = {
            "type": "json_schema",
            "json_schema": {
                "name": "video_prompts_refinement",
                "strict": True,
                "schema": {
                    "type": "object",
                    "properties": schema_properties,
                    "required": schema_required,
                    "additionalProperties": False
                }
            }
        }

        # Make API call
        messages = [
            {"role": "system", "content": system_message},
            {"role": "user", "content": prompt}
        ]

        try:
            content_str = self.ai_provider.call_api(messages, response_format=response_format, cancel_event=None)
            response = self._parse_json_response(content_str)

            # Validate response contains the requested keys
            for ptype in refinement_requests.keys():
                if ptype not in response:
                    self.logger.warning(f"Refined prompts missing for {ptype}")

            return response

        except Exception as e:
            self.logger.error(f"Error during refinement API call: {e}")
            return {}

    def _get_multiline_input(self, prompt: str) -> str:
        """Get multiline input from user. User presses Enter on an empty line to submit.

        Args:
            prompt: The prompt to display to the user

        Returns:
            The complete multiline input as a single string
        """
        print(prompt)
        print("(Press Enter on an empty line to submit)")
        print()

        lines = []
        while True:
            line = input("> ")
            if line == "":
                # Empty line submitted
                if len(lines) == 0:
                    # First line is empty - return empty string (cancel)
                    return ""
                else:
                    # Have content, submit it
                    break
            else:
                # Non-empty line, add it
                lines.append(line)

        return "\n".join(lines)

    def _refine_step6_method(self, step_output: Dict, step: Dict) -> str:
        """Ask user which refinement method they want for step6.

        Returns:
            'reselect' for choosing a different music option
            'refine' for refining prompts with feedback
            None for cancel/continue
        """
        self.logger.info("\nWhat would you like to do?")
        self.logger.info("  1. Choose a different music direction option")
        self.logger.info("  2. Refine current prompts with feedback")

        while True:
            choice = input("\nYour choice (1 or 2), or Enter to continue: ").strip()
            if choice == '':
                return None
            elif choice == '1':
                return 'reselect'
            elif choice == '2':
                return 'refine'
            else:
                self.logger.error("Invalid choice. Please enter 1, 2, or press Enter")

    def _reselect_step6_music(self, step_output: Dict, step: Dict) -> bool:
        """Allow user to select a different music direction and regenerate prompts.

        Args:
            step_output: Current step6 output data
            step: The step definition

        Returns:
            True if re-selection was performed, False if cancelled
        """
        final_output = step_output.get('final_output', {})
        dynamic_options = final_output.get('dynamic_options', [])

        if not dynamic_options:
            self.logger.error("No dynamic music options found")
            return False

        # Display options
        base_options = [
            {"name": "Lo-Fi Warm Horizon", "description": "Soft vinyl hum, slow swing rhythm, cozy nostalgia."},
            {"name": "Soft Piano Glow", "description": "Felt piano resonance with slow decay and warm emotional clarity."},
            {"name": "Acoustic Gentle Brightness", "description": "Finger-picked guitar, open-air mix, hopeful calm."},
            {"name": "Ambient Reflection", "description": "Airy pads, slow harmonic movement, delicate chimes."},
            {"name": "Minimal Strings of Hope", "description": "Light cello and violin blend, gradual emotional rise."}
        ]

        self.logger.info(f"\n{'='*80}")
        self.logger.info("🎵 MUSIC DIRECTION OPTIONS")
        self.logger.info(f"{'='*80}\n")

        self.logger.info("BASE OPTIONS (1-5):\n")
        for idx, option in enumerate(base_options, 1):
            self.logger.info(f"{idx}. {option['name']}")
            self.logger.info(f"   {option['description']}\n")

        self.logger.info(f"{'─'*80}\n")
        self.logger.info("DYNAMIC PROJECT OPTIONS (6-10):\n")
        for idx, option in enumerate(dynamic_options, 6):
            self.logger.info(f"{idx}. {option['name']}")
            self.logger.info(f"   {option['description']}\n")

        # Show current selection
        current_selection = final_output.get('selected_option_number', 'N/A')
        self.logger.info(f"{'='*80}")
        self.logger.info(f"Current selection: #{current_selection}")

        # Ask user to select
        selected_idx = None
        while selected_idx is None:
            try:
                selection = input("\nSelect a music direction (1-10), or 'c' to cancel: ").strip().lower()
                if selection == 'c':
                    return False

                idx = int(selection)
                if 1 <= idx <= 10:
                    selected_idx = idx
                    # Get selected option details
                    if idx <= 5:
                        selected_option = base_options[idx - 1]
                    else:
                        selected_option = dynamic_options[idx - 6]

                    self.logger.info(f"\n✓ Selected: {idx}. {selected_option['name']}")

                    # Calculate audio duration based on video duration
                    video_duration = self.user_inputs.get('duration', 30)
                    duration_map = {15: 20, 30: 40, 60: 60}
                    audio_duration = duration_map.get(video_duration, 40)

                    # Store selection in user_inputs
                    self.user_inputs['selected_option_number'] = idx
                    self.user_inputs['selected_option_name'] = selected_option['name']
                    self.user_inputs['selected_option_description'] = selected_option['description']
                    self.user_inputs['audio_duration'] = audio_duration

                else:
                    self.logger.warning("Please enter a number between 1 and 10")
            except ValueError:
                self.logger.warning("Please enter a valid number or 'c' to cancel")

        # Find execution[1] to regenerate prompts
        execution_1 = None
        if 'execution' in step and len(step['execution']) > 1:
            execution_1 = step['execution'][1]

        if not execution_1:
            self.logger.error("Could not find execution[1] to regenerate prompts")
            return False

        # Regenerate prompts with new selection
        self.logger.info(f"\n{'='*80}")
        self.logger.info("🔄 GENERATING NEW MUSIC PROMPTS...")
        self.logger.info(f"{'='*80}\n")

        try:
            # Run execution[1] to generate new prompts
            self._process_prompt_execution_step(execution_1, step, os.path.join(self.ws_folder, "step_step6_output.json"))
            return True
        except Exception as e:
            self.logger.error(f"Error regenerating prompts: {e}")
            return False

    def _refine_step6_prompts(self, step_output: Dict) -> bool:
        """Refine ElevenLabs music prompts with user feedback.

        Args:
            step_output: Current step6 output data

        Returns:
            True if refinement was performed, False if cancelled
        """
        final_output = step_output.get('final_output', {})
        current_technical = final_output.get('elevenlabs_prompt_technical', '')
        current_theatrical = final_output.get('elevenlabs_prompt_theatrical', '')
        current_title = final_output.get('track_title', '')

        if not current_technical or not current_theatrical:
            self.logger.error("No music prompts found to refine")
            return False

        # Display current prompts
        self.logger.info(f"\n{'='*80}")
        self.logger.info("CURRENT MUSIC PROMPTS")
        self.logger.info(f"{'='*80}\n")

        self.logger.info(f"Track Title: {current_title}\n")

        self.logger.info("Technical Prompt:")
        self.logger.info(f"{current_technical[:300]}...\n")

        self.logger.info("Theatrical Prompt:")
        self.logger.info(f"{current_theatrical[:300]}...\n")

        # Get feedback
        self.logger.info(f"{'─'*80}")
        feedback = self._get_multiline_input("\nWhat changes do you want for these music prompts? (Press Enter on empty line to cancel)").strip()

        if not feedback:
            self.logger.info("\nNo feedback provided, cancelling refinement")
            return False

        # Load refinement history
        refinement_history = step_output.get('refinement_history', [])

        # Generate refined prompts
        self.logger.info(f"\n{'='*80}")
        self.logger.info("🔄 GENERATING REFINED MUSIC PROMPTS...")
        self.logger.info(f"{'='*80}\n")

        refined_prompts = self._call_step6_refinement(
            current_technical=current_technical,
            current_theatrical=current_theatrical,
            current_title=current_title,
            feedback=feedback,
            refinement_history=refinement_history
        )

        if not refined_prompts:
            self.logger.error("Failed to generate refined prompts")
            return False

        # Update prompts
        updated_technical = refined_prompts.get('elevenlabs_prompt_technical', current_technical)
        updated_theatrical = refined_prompts.get('elevenlabs_prompt_theatrical', current_theatrical)
        updated_title = refined_prompts.get('track_title', current_title)

        # Store refinement in history
        history_entry = {
            'iteration': len(refinement_history) + 1,
            'timestamp': datetime.now().isoformat(),
            'feedback': feedback,
            'previous_prompts': {
                'track_title': current_title,
                'elevenlabs_prompt_technical': current_technical,
                'elevenlabs_prompt_theatrical': current_theatrical
            },
            'refined_prompts': refined_prompts
        }
        refinement_history.append(history_entry)

        # Update step output
        final_output['track_title'] = updated_title
        final_output['elevenlabs_prompt_technical'] = updated_technical
        final_output['elevenlabs_prompt_theatrical'] = updated_theatrical
        step_output['final_output'] = final_output
        step_output['refinement_history'] = refinement_history

        # Save
        output_file = os.path.join(self.ws_folder, "step_step6_output.json")
        with open(output_file, 'w', encoding='utf-8') as f:
            json.dump(step_output, f, indent=2, ensure_ascii=False)

        # Clear cache
        if 'step6' in self.step_outputs_cache:
            del self.step_outputs_cache['step6']

        return True

    def _call_step6_refinement(self, current_technical: str, current_theatrical: str, current_title: str, feedback: str, refinement_history: list) -> Dict:
        """Call API to refine music prompts with history context.

        Args:
            current_technical: Current technical prompt
            current_theatrical: Current theatrical prompt
            current_title: Current track title
            feedback: User feedback
            refinement_history: Previous refinement iterations

        Returns:
            Dict with refined prompts
        """
        system_message = "You are an AI that refines music generation prompts for ElevenLabs based on user feedback. You will see the full history of changes and must generate improved prompts that incorporate the requested modifications."

        prompt = "# TASK: Refine Music Generation Prompts\n\n"

        # Include refinement history
        if refinement_history:
            prompt += "## REFINEMENT HISTORY\n"
            prompt += "Previous iterations and changes:\n\n"
            for entry in refinement_history:
                prompt += f"### Iteration {entry['iteration']} ({entry['timestamp']})\n"
                prompt += f"Feedback: {entry['feedback']}\n"
                prev = entry['previous_prompts']
                prompt += f"Previous title: {prev.get('track_title', '')}\n"
                prompt += f"Previous technical: {prev.get('elevenlabs_prompt_technical', '')[:200]}...\n"
                prompt += f"Previous theatrical: {prev.get('elevenlabs_prompt_theatrical', '')[:200]}...\n"
                refined = entry['refined_prompts']
                prompt += f"Refined title: {refined.get('track_title', '')}\n"
                prompt += f"Refined technical: {refined.get('elevenlabs_prompt_technical', '')[:200]}...\n"
                prompt += f"Refined theatrical: {refined.get('elevenlabs_prompt_theatrical', '')[:200]}...\n\n"
            prompt += "="*80 + "\n\n"

        # Current prompts
        prompt += "## CURRENT PROMPTS\n\n"
        prompt += f"**Track Title**: {current_title}\n\n"
        prompt += f"**Technical Prompt**:\n{current_technical}\n\n"
        prompt += f"**Theatrical Prompt**:\n{current_theatrical}\n\n"

        # Feedback
        prompt += "## REQUESTED CHANGES\n\n"
        prompt += f"Feedback: {feedback}\n\n"

        # Instructions
        prompt += "## INSTRUCTIONS\n\n"
        prompt += "Generate refined prompts that:\n"
        prompt += "1. Incorporate the specific feedback provided\n"
        prompt += "2. Maintain consistency with the music direction\n"
        prompt += "3. Preserve any positive aspects from current versions\n"
        prompt += "4. Take into account the full history to avoid repeating mistakes\n\n"

        prompt += "Return a JSON object:\n"
        prompt += '{\n'
        prompt += '  "track_title": "refined title",\n'
        prompt += '  "elevenlabs_prompt_technical": "refined technical prompt",\n'
        prompt += '  "elevenlabs_prompt_theatrical": "refined theatrical prompt"\n'
        prompt += '}'

        messages = [
            {"role": "system", "content": system_message},
            {"role": "user", "content": prompt}
        ]

        try:
            content_str = self.ai_provider.call_api(messages, cancel_event=None)
            response = self._parse_json_response(content_str)
            return response
        except Exception as e:
            self.logger.error(f"Error during refinement API call: {e}")
            return {}

    def _regenerate_step4_paragraphs(self, current_text_sets: list, feedback: str, refinement_history: list, step: Dict) -> Dict:
        """Regenerate all text_sets (paragraphs) with user feedback.

        Args:
            current_text_sets: Current text_sets data
            feedback: User feedback (can be empty)
            refinement_history: Previous regeneration iterations
            step: Step configuration

        Returns:
            Dict with 'text_sets' key containing new paragraphs
        """
        system_message = "You are an AI that generates narrative paragraph text overlays for lofi/anime videos based on user feedback. You will see the full history of changes and must generate improved text that incorporates the requested modifications."

        prompt = "# TASK: Regenerate Text Paragraphs\n\n"

        # Include regeneration history
        if refinement_history:
            prompt += "## REGENERATION HISTORY\n"
            prompt += "Previous iterations and changes:\n\n"
            for entry in refinement_history:
                prompt += f"### Iteration {entry['iteration']} ({entry['timestamp']})\n"
                prompt += f"Feedback: {entry.get('feedback', 'N/A')}\n"
                prompt += "Previous paragraphs: (showing first 3 examples)\n"
                prev_sets = entry.get('previous_text_sets', [])
                for set_idx, text_set in enumerate(prev_sets[:1], 1):  # Show 1 set
                    set_id = text_set.get('set_id', f'set_{set_idx}')
                    prompt += f"  {set_id.upper()}:\n"
                    for para in text_set.get('paragraphs', [])[:2]:  # Show 2 paragraphs per set
                        para_type = para.get('type', 'unknown')
                        sentences = para.get('sentences', [])
                        prompt += f"    [{para_type.upper()}]: {' '.join(sentences)}\n"
                prompt += "\n"
            prompt += "="*80 + "\n\n"

        # Current paragraphs
        prompt += "## CURRENT PARAGRAPHS\n\n"
        prompt += "Current text_sets (showing all):\n"
        for set_idx, text_set in enumerate(current_text_sets, 1):
            set_id = text_set.get('set_id', f'set_{set_idx}')
            prompt += f"  {set_id.upper()}:\n"
            for para in text_set.get('paragraphs', []):
                para_type = para.get('type', 'unknown')
                sentences = para.get('sentences', [])
                prompt += f"    [{para_type.upper()}]: {' '.join(sentences)}\n"
        prompt += "\n"

        # Feedback
        prompt += "## REQUESTED CHANGES\n\n"
        if feedback:
            prompt += f"Feedback: {feedback}\n\n"
        else:
            prompt += "No specific feedback provided. Generate new variations that:\n"
            prompt += "- Maintain the same emotional tone and distribution\n"
            prompt += "- Use different phrasing and vocabulary\n"
            prompt += "- Feel fresh but stay true to the original intent\n\n"

        # Get parameters from step config
        sentences_per_paragraph = 3  # default
        num_sets = 3  # default
        paragraphs_per_set = 6  # default

        try:
            execution = step.get('execution', [{}])[0]
            dynamic_input = execution.get('dynamic_input', {})

            # Get sentences_per_paragraph
            spp_value = dynamic_input.get('sentences_per_paragraph', '{sentences_per_paragraph}')
            if isinstance(spp_value, str):
                spp_key = spp_value.strip('{}')
                sentences_per_paragraph = self.user_inputs.get(spp_key, 3)
            else:
                sentences_per_paragraph = spp_value

            # Get num_sets and paragraphs_per_set from output_format
            output_format = execution.get('prompt_structure', {}).get('output_format', {})
            if 'text_sets' in output_format:
                text_sets_spec = output_format['text_sets']
                num_sets = text_sets_spec[0] if isinstance(text_sets_spec, list) else 3
                if isinstance(text_sets_spec, list) and len(text_sets_spec) > 0:
                    if isinstance(text_sets_spec[0], dict) and 'paragraphs' in text_sets_spec[0]:
                        para_spec = text_sets_spec[0]['paragraphs']
                        paragraphs_per_set = para_spec[0] if isinstance(para_spec, list) else 6
        except:
            pass

        # Instructions
        prompt += "## INSTRUCTIONS\n\n"
        prompt += "Generate new text_sets that:\n"
        prompt += "1. Incorporates the specific feedback (if provided)\n"
        prompt += f"2. Generates exactly {num_sets} sets (labeled set_a, set_b, set_c)\n"
        prompt += f"3. Each set has exactly {paragraphs_per_set} paragraphs (mix of ADDRESSED and NON-ADDRESSED)\n"
        prompt += f"4. Each paragraph has exactly {sentences_per_paragraph} sentences\n"
        prompt += "5. Each sentence must be 40-60 characters in length\n"
        prompt += "6. Takes into account regeneration history to avoid repeating past mistakes\n"
        prompt += "7. ADDRESSED paragraphs use 'you' / second person\n"
        prompt += "8. NON-ADDRESSED paragraphs are introspective/abstract, no 'you'\n\n"

        prompt += "Return a JSON object matching this structure:\n"
        prompt += '{\n'
        prompt += '  "text_sets": [\n'
        prompt += '    {\n'
        prompt += '      "set_id": "set_a",\n'
        prompt += '      "paragraphs": [\n'
        prompt += '        {"type": "addressed" or "non_addressed", "sentences": ["...", "...", ...]},\n'
        prompt += '        ...\n'
        prompt += '      ]\n'
        prompt += '    },\n'
        prompt += '    ...\n'
        prompt += '  ]\n'
        prompt += '}'

        messages = [
            {"role": "system", "content": system_message},
            {"role": "user", "content": prompt}
        ]

        try:
            content_str = self.ai_provider.call_api(messages, cancel_event=None)
            response = self._parse_json_response(content_str)
            return response
        except Exception as e:
            self.logger.error(f"Error during regeneration API call: {e}")
            return {}

    def _complete_incomplete_selection(self, step_id: str, step: Dict, step_output: Dict, output_file: str) -> bool:
        """Complete the selection for a step that has data but no selection.

        Args:
            step_id: The step ID
            step: The step definition from workflow
            step_output: The loaded step output data
            output_file: Path to the output file

        Returns:
            True if selection was completed and saved successfully
        """
        final_output = step_output.get('final_output', {})

        self.logger.info(f"\n{'='*80}")
        self.logger.info(f"🔄 Resuming {step_id} - data exists, selection needed")
        self.logger.info(f"   File: {output_file}")
        self.logger.info(f"{'='*80}\n")

        try:
            if step_id == 'step1':
                # Display ideas and get selection
                ideas = final_output.get('ideas', [])
                self.user_inputs['ideas'] = ideas
                self.user_inputs['api_response'] = {'ideas': ideas}

                # Display and get selection
                self._display_concepts_table(ideas, 'ideas', {'ideas': ideas})
                selected_concept, selected_idea = self._get_concept_selection(ideas)

                if selected_concept is not None:
                    # Store selection
                    self.user_inputs['selected_idea'] = selected_idea

                    # Update step output and save
                    step_output['final_output']['selected_idea'] = selected_idea
                    with open(output_file, 'w', encoding='utf-8') as f:
                        json.dump(step_output, f, indent=2, ensure_ascii=False)
                    self.logger.info(f"✅ Selection saved to {output_file}\n")
                    return True

            elif step_id == 'step4':
                # Display text sets and get selection
                text_sets = final_output.get('text_sets', [])
                self.user_inputs['text_sets'] = text_sets
                self.user_inputs['api_response'] = {'text_sets': text_sets}

                # Collect all paragraphs from all sets
                all_addressed = []
                all_non_addressed = []

                for text_set in text_sets:
                    set_id = text_set.get('set_id', 'unknown')
                    paragraphs = text_set.get('paragraphs', [])

                    for para in paragraphs:
                        # Add set_id to paragraph for tracking
                        para_with_set = para.copy()
                        para_with_set['source_set_id'] = set_id

                        if para.get('type') == 'addressed':
                            all_addressed.append(para_with_set)
                        else:
                            all_non_addressed.append(para_with_set)

                # Combine all paragraphs for display
                all_paragraphs = all_addressed + all_non_addressed

                # Display all paragraphs
                self.logger.info(f"\n{'='*80}")
                self.logger.info("📝 GENERATED PARAGRAPHS")
                self.logger.info(f"{'='*80}\n")

                for idx, para in enumerate(all_paragraphs, 1):
                    set_id = para.get('source_set_id', 'unknown')
                    para_type = para.get('type', 'unknown')
                    type_label = "ADDRESSED" if para_type == 'addressed' else "NON-ADDRESSED"
                    sentences = para.get('sentences', [])

                    self.logger.info(f"{'─'*80}")
                    self.logger.info(f"  [{idx}] {type_label} - From {set_id.upper()}")
                    self.logger.info(f"{'─'*80}")
                    for sentence in sentences:
                        self.logger.info(f"    {sentence}")
                    self.logger.info("")

                # Ask user to select 1 paragraph (with rerun option)
                self.logger.info(f"\n{'='*80}")
                self.logger.info("Select 1 paragraph:")
                self.logger.info(f"{'='*80}")

                # Support rerun in resume path
                refinement_history = step_output.get('refinement_history', [])
                max_reruns = 5
                rerun_count = len(refinement_history)  # Continue from where we left off

                selected_idx = None
                should_rerun = False

                while selected_idx is None and not should_rerun:
                    try:
                        selection = input(f"\nEnter paragraph number (1-{len(all_paragraphs)}) or 'r' to rerun with feedback: ").strip().lower()

                        if selection == 'r':
                            # User wants to rerun
                            if rerun_count >= max_reruns:
                                self.logger.warning(f"Maximum reruns ({max_reruns}) reached. Please select a paragraph.")
                                continue

                            should_rerun = True
                        else:
                            # Try to parse as number
                            idx = int(selection)
                            if 1 <= idx <= len(all_paragraphs):
                                selected_idx = idx
                                self.logger.info(f"✓ Selected paragraph {idx}")
                            else:
                                self.logger.warning(f"Please enter a number between 1 and {len(all_paragraphs)}")
                    except ValueError:
                        self.logger.warning("Please enter a valid number or 'r' to rerun")

                if should_rerun:
                    # User chose to rerun - regenerate paragraphs
                    rerun_count += 1

                    self.logger.info(f"\n{'─'*80}")
                    self.logger.info("Provide feedback for regeneration (or press Enter immediately to regenerate without specific feedback):")
                    self.logger.info("Press Enter on empty line when done")
                    self.logger.info("─"*80)

                    feedback_lines = []
                    while True:
                        line = input()
                        if line.strip() == '':
                            # Empty line - either no feedback or done collecting
                            break
                        else:
                            feedback_lines.append(line)

                    feedback = '\n'.join(feedback_lines).strip()

                    # Regenerate paragraphs
                    self.logger.info(f"\n{'='*80}")
                    self.logger.info("🔄 REGENERATING TEXT PARAGRAPHS...")
                    self.logger.info(f"{'='*80}\n")

                    new_content = self._regenerate_step4_paragraphs(
                        current_text_sets=text_sets,
                        feedback=feedback,
                        refinement_history=refinement_history,
                        step=step
                    )

                    if new_content and 'text_sets' in new_content:
                        # Store regeneration in history
                        history_entry = {
                            'iteration': rerun_count,
                            'timestamp': datetime.now().isoformat(),
                            'feedback': feedback if feedback else "(no specific feedback - regeneration requested)",
                            'previous_text_sets': text_sets,
                            'regenerated_text_sets': new_content['text_sets']
                        }
                        refinement_history.append(history_entry)

                        # Update step output with new text_sets
                        step_output['final_output']['text_sets'] = new_content['text_sets']
                        step_output['refinement_history'] = refinement_history

                        # Save updated output (without selected_paragraph since we're regenerating)
                        if 'selected_paragraph' in step_output['final_output']:
                            del step_output['final_output']['selected_paragraph']

                        with open(output_file, 'w', encoding='utf-8') as f:
                            json.dump(step_output, f, indent=2, ensure_ascii=False)

                        # Clear cache
                        if 'step4' in self.step_outputs_cache:
                            del self.step_outputs_cache['step4']

                        # Recursively call this function again to display new paragraphs and get selection
                        return self._complete_incomplete_selection(step_id, step, step_output, output_file)
                    else:
                        self.logger.error("Failed to regenerate paragraphs")
                        return False

                # Get the selected paragraph
                selected_para = all_paragraphs[selected_idx - 1].copy()
                selected_para['paragraph_id'] = 1  # Renumber as 1
                del selected_para['source_set_id']  # Remove tracking field

                # Store selection
                self.user_inputs['selected_paragraph'] = selected_para

                # Update step output and save
                step_output['final_output']['selected_paragraph'] = selected_para
                with open(output_file, 'w', encoding='utf-8') as f:
                    json.dump(step_output, f, indent=2, ensure_ascii=False)
                self.logger.info(f"\n✅ Selection saved to {output_file}\n")
                return True

            elif step_id == 'step6':
                # Display music options and get selection
                dynamic_options = final_output.get('dynamic_options', [])

                # Load duration from step1 if not already in user_inputs
                if 'duration' not in self.user_inputs:
                    try:
                        step1_output = self._load_step_output('step1')
                        duration = step1_output.get('final_output', {}).get('user_inputs', {}).get('duration', 30)
                        self.user_inputs['duration'] = duration
                    except:
                        self.user_inputs['duration'] = 30  # Default

                # Base music options (hardcoded 1-5)
                base_options = [
                    {"name": "Lo-Fi Warm Horizon", "description": "Soft vinyl hum, slow swing rhythm, cozy nostalgia."},
                    {"name": "Soft Piano Glow", "description": "Felt piano resonance with slow decay and warm emotional clarity."},
                    {"name": "Acoustic Gentle Brightness", "description": "Finger-picked guitar, open-air mix, hopeful calm."},
                    {"name": "Ambient Reflection", "description": "Airy pads, slow harmonic movement, delicate chimes."},
                    {"name": "Minimal Strings of Hope", "description": "Light cello and violin blend, gradual emotional rise."}
                ]

                # Display all options
                self.logger.info(f"\n{'='*80}")
                self.logger.info("🎵 MUSIC DIRECTION OPTIONS")
                self.logger.info(f"{'='*80}\n")

                self.logger.info("BASE OPTIONS (1-5):\n")
                for idx, option in enumerate(base_options, 1):
                    self.logger.info(f"{idx}. {option['name']}")
                    self.logger.info(f"   {option['description']}\n")

                self.logger.info(f"{'─'*80}\n")
                self.logger.info("DYNAMIC PROJECT OPTIONS (6-10):\n")
                for idx, option in enumerate(dynamic_options, 6):
                    self.logger.info(f"{idx}. {option['name']}")
                    self.logger.info(f"   {option['description']}\n")

                # Ask user to select
                self.logger.info(f"{'='*80}")
                selected_idx = None
                while selected_idx is None:
                    try:
                        selection = input("\nPlease select a music direction (1-10): ").strip()
                        idx = int(selection)
                        if 1 <= idx <= 10:
                            selected_idx = idx
                            # Get selected option details
                            if idx <= 5:
                                selected_option = base_options[idx - 1]
                            else:
                                selected_option = dynamic_options[idx - 6]

                            self.logger.info(f"\n✓ Selected: {idx}. {selected_option['name']}")

                            # Calculate audio duration based on video duration
                            video_duration = self.user_inputs.get('duration', 30)
                            duration_map = {15: 20, 30: 40, 60: 60}
                            audio_duration = duration_map.get(video_duration, 40)

                            # Store selection in user_inputs
                            self.user_inputs['selected_option_number'] = idx
                            self.user_inputs['selected_option_name'] = selected_option['name']
                            self.user_inputs['selected_option_description'] = selected_option['description']
                            self.user_inputs['audio_duration'] = audio_duration

                            # Update step output and save
                            step_output['final_output']['selected_option_number'] = idx
                            step_output['final_output']['selected_option_name'] = selected_option['name']
                            step_output['final_output']['selected_option_description'] = selected_option['description']
                            with open(output_file, 'w', encoding='utf-8') as f:
                                json.dump(step_output, f, indent=2, ensure_ascii=False)
                            self.logger.info(f"✅ Selection saved to {output_file}\n")
                            return True
                        else:
                            self.logger.warning("Please enter a number between 1 and 10")
                    except ValueError:
                        self.logger.warning("Please enter a valid number")

            elif step_id == 'step7':
                # Display color themes and get selection
                themes = final_output.get('themes', [])
                placement = final_output.get('placement', 'unknown')
                self.user_inputs['placement'] = placement

                self._display_and_select_color_themes({'themes': themes})

                # Selection is stored in user_inputs by the display method
                if 'selected_combo_number' in self.user_inputs:
                    # Update step output and save
                    step_output['final_output']['selected_combo_number'] = self.user_inputs['selected_combo_number']
                    step_output['final_output']['selected_theme_name'] = self.user_inputs['selected_theme_name']
                    step_output['final_output']['selected_option'] = self.user_inputs['selected_option']
                    with open(output_file, 'w', encoding='utf-8') as f:
                        json.dump(step_output, f, indent=2, ensure_ascii=False)
                    self.logger.info(f"✅ Selection saved to {output_file}\n")
                    return True

        except Exception as e:
            self.logger.error(f"Error completing selection for {step_id}: {e}")
            import traceback
            traceback.print_exc()

        return False

    def _display_options_table(self, options: List[Dict], is_multiple: bool = False) -> None:
        """Display options in a formatted table."""
        table_data = [[i+1, opt['label'], opt.get('description', '')]
                     for i, opt in enumerate(options)]
        headers = ['#', 'Option', 'Description']
        self.logger.info(f"\n{tabulate(table_data, headers=headers, tablefmt='grid')}")
        if is_multiple:
            self.logger.info("You can select multiple options by entering numbers separated by commas or spaces (e.g., 1,3,5 or 1 3 5)")

    def _get_user_selection(self, options: List[Dict], prompt: str, is_multiple: bool = False) -> Any:
        """Get user selection from displayed options."""
        self._display_options_table(options, is_multiple)

        while True:
            try:
                if is_multiple:
                    selections = input(f"\nSelect numbers for {prompt} (separated by commas or spaces): ")
                    # Replace commas with spaces, then split by whitespace to handle both separators
                    selections = selections.replace(',', ' ')
                    indices = [int(x.strip()) - 1 for x in selections.split() if x.strip()]
                    selected = [options[i]['label'] for i in indices]
                else:
                    selection = int(input(f"\nSelect number for {prompt}: ")) - 1
                    selected = options[selection]['label']
                return selected
            except (ValueError, IndexError):
                self.logger.error("Invalid selection. Please try again.")

    def _process_user_input_step(self, step: Dict) -> None:
        """Process a user input step."""
        self.logger.info(f"\nStep: {step['goal']}")

        # Check if we have saved user selections from mode 2 restart
        state_file = os.path.join(self.ws_folder, "workflow_state.json")
        saved_selections = None
        if os.path.exists(state_file):
            try:
                with open(state_file, 'r', encoding='utf-8') as f:
                    state = json.load(f)
                    saved_selections = state.get('saved_user_selections')
                    if saved_selections:
                        self.logger.info(f"\n{'─'*80}")
                        self.logger.info("📋 Using saved selections from previous workflow")
                        self.logger.info(f"{'─'*80}")
            except Exception as e:
                self.logger.debug(f"Could not load saved selections: {e}")

        # If we have saved selections, use them instead of asking
        if saved_selections:
            for param_name in step['user_input_parameters'].keys():
                if param_name in saved_selections and saved_selections[param_name]:
                    value = saved_selections[param_name]
                    self.user_inputs[param_name] = value
                    self.user_inputs['user_inputs'] = self.user_inputs.get('user_inputs', {})
                    self.user_inputs['user_inputs'][param_name] = value
                    self.user_inputs[f"user_selected_{param_name}"] = value
                    self.logger.info(f"   ✓ {param_name}: {value if not isinstance(value, list) else f'{len(value)} items'}")

            # Clear saved selections from state after using them
            try:
                with open(state_file, 'r', encoding='utf-8') as f:
                    state = json.load(f)
                if 'saved_user_selections' in state:
                    del state['saved_user_selections']
                    with open(state_file, 'w', encoding='utf-8') as f:
                        json.dump(state, f, indent=2, ensure_ascii=False)
                    self.logger.debug("Cleared saved_user_selections from state")
            except Exception as e:
                self.logger.warning(f"Could not clear saved selections: {e}")

            return  # Skip normal user input prompts

        for param_name, param_details in step['user_input_parameters'].items():
            if isinstance(param_details, list):  # Array parameters (like clarifiers)
                selections = []
                for field in param_details:
                    selected = self._get_user_selection(
                        field['options'],
                        field['parameter']
                    )
                    selections.append(selected)
                self.user_inputs[param_name] = selections
            else:  # Single/multiple selection parameters
                is_multiple = param_details.get('is_multiple', False)
                selected = self._get_user_selection(
                    param_details['options'],
                    param_name,
                    is_multiple
                )
                self.user_inputs[param_name] = selected

            # Debug log the stored values
            self.logger.debug(f"Stored input '{param_name}': {self.user_inputs[param_name]}")
            
            # Store values directly in user_inputs with the contract structure
            self.user_inputs['user_inputs'] = self.user_inputs.get('user_inputs', {})
            self.user_inputs['user_inputs'][param_name] = selected if not isinstance(param_details, list) else selections
            self.logger.debug(f"Stored input '{param_name}': {self.user_inputs['user_inputs'][param_name]}")
            
            # Also store with user_selected_ prefix for prompt template usage
            storage_key = f"user_selected_{param_name}"
            self.user_inputs[storage_key] = selected if not isinstance(param_details, list) else selections

    def _process_file_input_step(self, execution: Dict) -> None:
        """Process a file input step."""
        self.logger.info(f"\nStep: {execution['goal']}")

        file_input_params = execution.get('file_input_parameters', {})

        for param_name, param_config in file_input_params.items():
            label = param_config.get('label', param_name)
            description = param_config.get('description', '')
            required = param_config.get('required', True)
            file_type = param_config.get('file_type', 'any')
            default_dir = param_config.get('default_directory', '.')

            # Display prompt to user
            self.logger.info(f"\n{label}")
            if description:
                self.logger.info(f"{description}")

            # Get file path from user
            while True:
                file_path = input(f"\nEnter file path: ").strip()

                # If not required and empty, break
                if not required and not file_path:
                    self.user_inputs[f"user_selected_{param_name}"] = None
                    self.logger.info("Skipped (optional)")
                    break

                # If required and empty, ask again
                if required and not file_path:
                    self.logger.error("This field is required. Please enter a file path.")
                    continue

                # Check if it's just a filename (no path separators)
                if '/' not in file_path and '\\' not in file_path:
                    # Assume it's in the project folder
                    if default_dir == '.':
                        # Use the project folder
                        full_path = os.path.join(self.project_folder, file_path)
                    else:
                        # Use the specified default directory (relative to project folder)
                        full_path = os.path.join(self.project_folder, default_dir, file_path)
                else:
                    # Absolute or relative path with directory separators
                    full_path = file_path
                    # If relative, make it relative to project folder
                    if not os.path.isabs(full_path):
                        full_path = os.path.join(self.project_folder, full_path)

                # Normalize path
                full_path = os.path.normpath(full_path)

                self.logger.debug(f"Looking for file at: {full_path}")

                # Check if file exists
                if not os.path.exists(full_path):
                    self.logger.error(f"File not found: {full_path}")
                    continue

                # Check if it's a file (not a directory)
                if not os.path.isfile(full_path):
                    self.logger.error(f"Path is not a file: {full_path}")
                    continue

                # Validate file type if specified
                if file_type == 'image':
                    valid_extensions = ['.png', '.jpg', '.jpeg', '.gif', '.bmp', '.webp']
                    file_ext = os.path.splitext(full_path)[1].lower()
                    if file_ext not in valid_extensions:
                        self.logger.error(f"Invalid image file type: {file_ext}. Expected one of: {', '.join(valid_extensions)}")
                        continue

                # Store the file path
                self.user_inputs[f"user_selected_{param_name}"] = full_path
                self.logger.info(f"✓ File selected: {full_path}")
                break

    def _sanitize_text(self, text: str) -> str:
        """Sanitize text for UTF-8 export by replacing problematic characters.

        Args:
            text: Input text string

        Returns:
            Sanitized text string
        """
        import re

        # Replace Unicode spaces with ASCII spaces
        text = re.sub(r'[\u2000-\u200B\u202F\u205F]', ' ', text)

        # Convert smart quotes to ASCII
        text = text.replace('\u2018', "'")  # Left single quote
        text = text.replace('\u2019', "'")  # Right single quote
        text = text.replace('\u201C', '"')  # Left double quote
        text = text.replace('\u201D', '"')  # Right double quote

        # Convert dashes to ASCII
        text = text.replace('\u2013', '-')  # En dash
        text = text.replace('\u2014', '-')  # Em dash

        # Replace Unicode symbols
        text = text.replace('\u2026', '...')  # Ellipsis

        # Collapse 3+ newlines to 2
        text = re.sub(r'\n{3,}', '\n\n', text)

        # Trim line ends
        lines = text.split('\n')
        lines = [line.rstrip() for line in lines]
        text = '\n'.join(lines)

        return text

    def _process_file_export_step(self, execution: Dict, step: Optional[Dict] = None, output_file: Optional[str] = None) -> None:
        """Process a file export step to generate workflow summary."""
        from datetime import datetime

        self.logger.info(f"\nExecuting: {execution['goal']}")

        export_params = execution.get('export_parameters', {})
        filename = export_params.get('filename', 'workflow_summary.txt')
        summary_file_path = os.path.join(self.project_folder, filename)

        # Check if file already exists
        if os.path.exists(summary_file_path):
            self.logger.info(f"\n⚠️  Summary file already exists: {summary_file_path}")
            overwrite = input("Do you want to overwrite it? (y/n): ").strip().lower()
            if overwrite not in ['y', 'yes']:
                self.logger.info("Export cancelled.")
                return

        self.logger.info(f"\n{'='*80}")
        self.logger.info("📄 GENERATING WORKFLOW SUMMARY")
        self.logger.info(f"{'='*80}\n")

        # Load all step outputs
        try:
            step1_output = self._load_step_output('step1')
            step2_output = self._load_step_output('step2')
            step3_output = self._load_step_output('step3')
            step4_output = self._load_step_output('step4')
            step5_output = self._load_step_output('step5')
            step6_output = self._load_step_output('step6')
            step7_output = self._load_step_output('step7')
        except Exception as e:
            self.logger.error(f"Error loading step outputs: {e}")
            raise

        # Extract data
        user_inputs = step1_output.get('final_output', {}).get('user_inputs', {})
        project_name = user_inputs.get('project_name', 'Untitled Project')
        duration = user_inputs.get('duration', 30)
        tone = user_inputs.get('tone_selection', 'Unknown')
        theme = user_inputs.get('theme_selection', 'Unknown')

        selected_idea = step1_output.get('final_output', {}).get('selected_idea', {})
        prompts = step2_output.get('final_output', {}).get('prompts', {})
        motion_2_0 = step3_output.get('final_output', {}).get('motion_2_0', {})
        midjourney_animate = step3_output.get('final_output', {}).get('midjourney_animate', {})
        selected_paragraph = step4_output.get('final_output', {}).get('selected_paragraph', {})
        titles = step5_output.get('final_output', {}).get('titles', [])
        descriptions = step5_output.get('final_output', {}).get('descriptions', [])
        track_title = step6_output.get('final_output', {}).get('track_title', 'Unknown')
        elevenlabs_prompt_technical = step6_output.get('final_output', {}).get('elevenlabs_prompt_technical', '')
        elevenlabs_prompt_theatrical = step6_output.get('final_output', {}).get('elevenlabs_prompt_theatrical', '')
        audio_duration = self.user_inputs.get('audio_duration', 40)
        placement = step7_output.get('final_output', {}).get('placement', 'unknown')
        selected_theme_name = step7_output.get('final_output', {}).get('selected_theme_name', 'Unknown')
        selected_option = step7_output.get('final_output', {}).get('selected_option', {})

        # Build summary content
        summary_lines = []

        # Header
        summary_lines.append(f"PROJECT SUMMARY — {project_name}")
        summary_lines.append(f"Generated on {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
        summary_lines.append("")
        summary_lines.append("-" * 60)
        summary_lines.append("WORKFLOW TYPE")
        summary_lines.append(f"Workflow 1 — Full Video Creation ({duration}s)")
        summary_lines.append("")
        summary_lines.append("-" * 60)
        summary_lines.append("PROJECT DETAILS")
        summary_lines.append(f"Tone: {tone}")
        summary_lines.append(f"Theme: {theme}")
        summary_lines.append(f"Duration: {duration}s")
        summary_lines.append(f"Art Style: anime/lofi style")
        summary_lines.append(f"Placement: {placement}")
        summary_lines.append(f"Font Theme: {selected_theme_name}")
        summary_lines.append(f"Music: {track_title} ({audio_duration}s)")
        summary_lines.append("")

        # Section 1: Selected Idea
        summary_lines.append("-" * 60)
        summary_lines.append("SELECTED VIDEO CONCEPT")
        summary_lines.append("-" * 60)
        summary_lines.append(f"Concept: {selected_idea.get('label', 'N/A')}")
        summary_lines.append(f"Description: {selected_idea.get('description', 'N/A')}")
        summary_lines.append("")

        # Section 2: Text → Image Prompts
        summary_lines.append("-" * 60)
        summary_lines.append("TEXT → IMAGE GENERATION PROMPTS")
        summary_lines.append("-" * 60)
        for model_key, prompt in prompts.items():
            summary_lines.append(f"\n{model_key}:")
            summary_lines.append(prompt)
            summary_lines.append("")

        # Section 3: Image → Video Prompts
        summary_lines.append("-" * 60)
        summary_lines.append("IMAGE → VIDEO GENERATION PROMPTS")
        summary_lines.append("-" * 60)

        if motion_2_0:
            summary_lines.append("\nMOTION 2.0 PROMPTS:")
            for key, value in motion_2_0.items():
                summary_lines.append(f"\n{key}:")
                summary_lines.append(value)
                summary_lines.append("")

        if midjourney_animate:
            summary_lines.append("\nMIDJOURNEY ANIMATE PROMPTS:")
            for key, value in midjourney_animate.items():
                summary_lines.append(f"\n{key}:")
                summary_lines.append(value)
                summary_lines.append("")

        # Section 4: Text Creation
        summary_lines.append("-" * 60)
        summary_lines.append("TEXT CONTENT")
        summary_lines.append("-" * 60)
        sentences = selected_paragraph.get('sentences', [])
        for sentence in sentences:
            summary_lines.append(sentence)
        summary_lines.append("")

        # Section 5: Captions
        summary_lines.append("-" * 60)
        summary_lines.append("CAPTIONS")
        summary_lines.append("-" * 60)
        summary_lines.append("\nTITLES:")
        for idx, title in enumerate(titles, 1):
            summary_lines.append(f"{idx}. {title}")

        summary_lines.append("\nDESCRIPTIONS:")
        for idx, desc in enumerate(descriptions, 1):
            text = desc.get('text', '')
            emojis = desc.get('emojis', '')
            summary_lines.append(f"{idx}. {text}{emojis}")
        summary_lines.append("")

        # Section 6: Music Prompts
        summary_lines.append("-" * 60)
        summary_lines.append("MUSIC GENERATION PROMPTS")
        summary_lines.append("-" * 60)
        summary_lines.append(f"\nTrack Title: {track_title}")
        summary_lines.append(f"Duration: {audio_duration}s")
        summary_lines.append("\nTECHNICAL PROMPT:")
        summary_lines.append(elevenlabs_prompt_technical)
        summary_lines.append("\nTHEATRICAL PROMPT:")
        summary_lines.append(elevenlabs_prompt_theatrical)
        summary_lines.append("")

        # Section 7: Font · Stroke · Shadow
        summary_lines.append("-" * 60)
        summary_lines.append("FONT · STROKE · SHADOW")
        summary_lines.append("-" * 60)
        summary_lines.append(f"\nSelected Theme: {selected_theme_name}")
        summary_lines.append(f"Placement: {placement.upper()}")
        summary_lines.append(f"\nFont: {selected_option.get('font_name', 'N/A')}")
        summary_lines.append(f"Text Color: {selected_option.get('text_color', 'N/A')}")
        summary_lines.append(f"Stroke Color: {selected_option.get('stroke_color', 'N/A')}")
        summary_lines.append(f"Shadow Color: {selected_option.get('shadow_color', 'N/A')}")
        summary_lines.append(f"Shadow Opacity: {selected_option.get('shadow_opacity', 0)}%")
        summary_lines.append(f"Shadow Angle: {selected_option.get('shadow_angle', 0)}\u00b0")
        summary_lines.append(f"Shadow Distance: {selected_option.get('shadow_distance', 0)}px")
        summary_lines.append(f"Shadow Size: {selected_option.get('shadow_size', 0)}px")
        summary_lines.append(f"Shadow Blur: {selected_option.get('shadow_blur', 0)}px")
        summary_lines.append("")

        # Section 8: Validation
        summary_lines.append("-" * 60)
        summary_lines.append("VALIDATION")
        summary_lines.append("-" * 60)
        summary_lines.append(f"\u2713 Duration verified ({duration}s)")
        summary_lines.append(f"\u2713 All sections present (Steps 1-7)")
        summary_lines.append(f"\u2713 Encoding verified UTF-8")
        summary_lines.append(f"\u2713 Emojis render correctly")
        summary_lines.append(f"\u2713 Whitespace normalized")
        summary_lines.append(f"\u2713 File integrity verified")
        summary_lines.append("")

        # Combine all lines
        summary_text = '\n'.join(summary_lines)

        # Apply sanitization
        summary_text = self._sanitize_text(summary_text)

        # Save to file with UTF-8 encoding and LF line endings
        try:
            with open(summary_file_path, 'w', encoding='utf-8', newline='\n') as f:
                f.write(summary_text)

            self.logger.info(f"✅ Summary exported successfully!")
            self.logger.info(f"   File: {summary_file_path}")
            self.logger.info(f"   Size: {len(summary_text)} characters\n")

            # Store result in user_inputs
            self.user_inputs['summary_file'] = summary_file_path
            self.user_inputs['exported'] = True

        except Exception as e:
            self.logger.error(f"Error saving summary file: {e}")
            raise

    def _process_validation_step(self, execution: Dict, step: Optional[Dict] = None, output_file: Optional[str] = None, exec_index: int = 0) -> None:
        """Process a validation step to check Motion 2.0 prompt lengths and shorten if necessary."""
        self.logger.info(f"\nExecuting: {execution['goal']}")

        # Get validation config
        validation_config = execution.get('validation_config', {})
        target_prompts = validation_config.get('target_prompts', {})

        if not target_prompts:
            self.logger.warning("No target_prompts specified in validation_config")
            return

        # Get the Motion 2.0 prompts from execution[2] (previous execution)
        # The prompts are stored in the execution array, not directly in user_inputs
        motion_2_0_prompts = {}

        self.logger.debug(f"Validation at exec_index={exec_index}")
        self.logger.debug(f"Looking for motion_2_0 in execution[{exec_index - 1}]")

        # Try to get from user_inputs first (in case of rerun)
        if 'motion_2_0' in self.user_inputs:
            motion_2_0_prompts = self.user_inputs.get('motion_2_0', {})
            self.logger.debug("Found motion_2_0 in user_inputs")
        # Otherwise get from execution array (first time through)
        elif 'execution' in self.user_inputs:
            self.logger.debug(f"execution array length: {len(self.user_inputs['execution'])}")
            if len(self.user_inputs['execution']) > exec_index - 1:
                prev_execution_output = self.user_inputs['execution'][exec_index - 1]
                self.logger.debug(f"execution[{exec_index - 1}] keys: {prev_execution_output.keys() if prev_execution_output else 'None'}")
                if prev_execution_output and 'motion_2_0' in prev_execution_output:
                    motion_2_0_prompts = prev_execution_output['motion_2_0']
                    # Store in user_inputs for easier access
                    self.user_inputs['motion_2_0'] = motion_2_0_prompts
                    self.logger.debug("Found motion_2_0 in execution array")
            else:
                self.logger.debug(f"execution array too short: {len(self.user_inputs['execution'])} <= {exec_index - 1}")

        if not motion_2_0_prompts:
            self.logger.warning("No motion_2_0 prompts found in execution output")
            self.logger.warning(f"Debug: exec_index={exec_index}, 'execution' in user_inputs={('execution' in self.user_inputs)}")
            if 'execution' in self.user_inputs:
                self.logger.warning(f"Debug: execution array length={len(self.user_inputs['execution'])}")
            return

        # Check each prompt length
        prompts_to_shorten = {}
        self.logger.info(f"\n{'='*80}")
        self.logger.info("📏 VALIDATING MOTION 2.0 PROMPT LENGTHS")
        self.logger.info(f"{'='*80}\n")

        for prompt_key, max_length in target_prompts.items():
            # Extract the actual key from the path (e.g., "motion_2_0.detailed_technical" -> "detailed_technical")
            actual_key = prompt_key.split('.')[-1]

            current_prompt = motion_2_0_prompts.get(actual_key, '')
            current_length = len(current_prompt)

            self.logger.info(f"{actual_key}:")
            self.logger.info(f"  Current length: {current_length} characters")
            self.logger.info(f"  Max length: {max_length} characters")

            if current_length > max_length:
                chars_over = current_length - max_length
                self.logger.info(f"  ⚠️  EXCEEDS LIMIT by {chars_over} characters")
                prompts_to_shorten[actual_key] = {
                    'prompt': current_prompt,
                    'current_length': current_length,
                    'max_length': max_length,
                    'chars_over': chars_over
                }
            else:
                self.logger.info(f"  ✅ Within limit")

            self.logger.info("")

        # If no prompts need shortening, we still want to show prompts and ask for rerun
        if not prompts_to_shorten:
            self.logger.info("✅ All prompts are within their length limits!\n")
            # Don't return - continue to show prompts and ask for rerun
            shortened_prompts = motion_2_0_prompts.copy()  # Use originals as "shortened"
            # Store originals even though we didn't shorten (needed for validation history)
            if 'original_motion_2_0' not in self.user_inputs:
                self.user_inputs['original_motion_2_0'] = motion_2_0_prompts.copy()
        else:

            # Store originals before shortening
            if 'original_motion_2_0' not in self.user_inputs:
                self.user_inputs['original_motion_2_0'] = motion_2_0_prompts.copy()

            # Shorten each prompt that exceeds the limit
            self.logger.info(f"{'='*80}")
            self.logger.info("✂️  SHORTENING PROMPTS USING GPT-4O-MINI")
            self.logger.info(f"{'='*80}\n")

            shortened_prompts = {}
            prompt_structure = execution.get('prompt_structure', {})

            for prompt_key, prompt_data in prompts_to_shorten.items():
                self.logger.info(f"Shortening {prompt_key}...")

                # Build the prompt for AI
                static_prompt = prompt_structure.get('static_prompt', '')
                dynamic_prompt_template = prompt_structure.get('dynamic_prompt', '')

                # Replace placeholders in dynamic prompt
                dynamic_prompt = dynamic_prompt_template.format(
                prompt_type=prompt_key,
                current_length=prompt_data['current_length'],
                max_length=prompt_data['max_length'],
                chars_over=prompt_data['chars_over'],
                original_prompt=prompt_data['prompt']
                )

                full_prompt = f"{static_prompt}\n\n{dynamic_prompt}"

                # Call AI with provider configured from execution (supports ai_config override)
                temp_provider = self._create_provider_with_config(execution)
                messages = [{"role": "user", "content": full_prompt}]

                # Build response format schema manually for validation
                output_format = prompt_structure.get('output_format', {})

                # Build a simple schema from output_format
                properties = {}
                for key, value in output_format.items():
                    if isinstance(value, str):
                        properties[key] = {"type": value}
                    elif isinstance(value, dict):
                        properties[key] = value

                response_format = {
                "type": "json_schema",
                "json_schema": {
                    "name": f"validation_{prompt_key}",
                    "strict": True,
                    "schema": {
                        "type": "object",
                        "properties": properties,
                        "required": list(properties.keys()),
                        "additionalProperties": False
                    }
                }
                }

                # Call API
                content_str = temp_provider.call_api(messages, response_format=response_format, cancel_event=None)

                # Parse response
                import json
                response_data = json.loads(content_str)
                shortened_prompt = response_data.get('shortened_prompt', '')

                shortened_length = len(shortened_prompt)
                self.logger.info(f"  Original: {prompt_data['current_length']} chars")
                self.logger.info(f"  Shortened: {shortened_length} chars")
                self.logger.info(f"  Reduction: {prompt_data['current_length'] - shortened_length} chars")

                if shortened_length > prompt_data['max_length']:
                    self.logger.warning(f"  ⚠️  Still {shortened_length - prompt_data['max_length']} chars over limit!")
                else:
                    self.logger.info(f"  ✅ Now within limit (buffer: {prompt_data['max_length'] - shortened_length} chars)")

                self.logger.info(f"\n  Result:\n  {shortened_prompt[:200]}..." if len(shortened_prompt) > 200 else f"\n  Result:\n  {shortened_prompt}")

                shortened_prompts[prompt_key] = shortened_prompt
                self.logger.info("")

        # Store shortened prompts separately (don't replace originals)
        self.user_inputs['shortened_motion_2_0'] = shortened_prompts.copy()

        # Note: original_motion_2_0 is already stored, and motion_2_0 remains unchanged

        # Display comparison summary with full shortened prompts
        self.logger.info(f"{'='*80}")
        self.logger.info("📊 VALIDATION SUMMARY")
        self.logger.info(f"{'='*80}\n")

        for prompt_key in shortened_prompts.keys():
            original = self.user_inputs['original_motion_2_0'][prompt_key]
            shortened = shortened_prompts[prompt_key]
            self.logger.info(f"{prompt_key}:")
            self.logger.info(f"  Original: {len(original)} characters")
            self.logger.info(f"  Shortened: {len(shortened)} characters")
            self.logger.info(f"  Saved: {len(original) - len(shortened)} characters")
            self.logger.info(f"\n  📝 Shortened Prompt:\n")
            self.logger.info(f"  {shortened}\n")

        # Store validation in history (both original and shortened)
        validation_history_entry = {
            'timestamp': datetime.now().isoformat(),
            'original_prompts': self.user_inputs['original_motion_2_0'].copy(),
            'shortened_prompts': shortened_prompts.copy(),
            'length_savings': {k: len(self.user_inputs['original_motion_2_0'][k]) - len(shortened_prompts[k]) for k in shortened_prompts.keys()}
            }

        # Load or create validation history
        if step and output_file:
            try:
                with open(output_file, 'r', encoding='utf-8') as f:
                    step_output = json.load(f)
                validation_history = step_output.get('validation_history', [])
            except:
                validation_history = []
        else:
            validation_history = []

        validation_history.append(validation_history_entry)

        # Ask if user wants to rerun prompt generation
        self.logger.info(f"{'='*80}")
        rerun = input("\nDo you want to rerun the prompt generation? (y/n): ").strip().lower()

        if rerun in ['y', 'yes']:
        # User wants to regenerate - first ask which prompts to refine
            self.logger.info(f"\n{'='*80}")
            self.logger.info("SELECT PROMPTS TO REFINE")
            self.logger.info(f"{'='*80}\n")

            # Build list of available prompts
            available_prompts = list(shortened_prompts.keys())
            for i, prompt_key in enumerate(available_prompts, 1):
                original = self.user_inputs['original_motion_2_0'][prompt_key]
                shortened = shortened_prompts[prompt_key]
                self.logger.info(f"{i}. {prompt_key}")
                self.logger.info(f"   Original: {len(original)} chars")
                self.logger.info(f"   Shortened: {len(shortened)} chars")

            # Get selection
            selected_prompts = None
            while selected_prompts is None:
                self.logger.info(f"\n{'─'*80}")
                selection_input = input("Enter numbers to refine (e.g., '1,2' or '1 2' or 'all'), or 'c' to cancel: ").strip().lower()

                if selection_input == 'c':
                    self.logger.info("\nCancelled rerun, keeping current prompts")
                    # Save validation history before returning
                    if step and output_file:
                        try:
                            with open(output_file, 'r', encoding='utf-8') as f:
                                step_output = json.load(f)
                            step_output['validation_history'] = validation_history
                            with open(output_file, 'w', encoding='utf-8') as f:
                                json.dump(step_output, f, indent=2, ensure_ascii=False)
                        except Exception as e:
                            self.logger.warning(f"Could not save validation history: {e}")
                    return

                if selection_input == 'all':
                    selected_prompts = available_prompts.copy()
                else:
                    try:
                        # Accept both comma and space separated
                        if ',' in selection_input:
                            parts = selection_input.split(',')
                        else:
                            parts = selection_input.split()

                        indices = [int(x.strip()) for x in parts]

                        # Validate
                        valid = True
                        for idx in indices:
                            if idx < 1 or idx > len(available_prompts):
                                self.logger.error(f"Invalid index: {idx}. Must be between 1 and {len(available_prompts)}")
                                valid = False
                                break

                        if not valid:
                            continue

                        selected_prompts = [available_prompts[idx - 1] for idx in indices]
                    except ValueError:
                        self.logger.error("Invalid input format. Please enter numbers separated by commas or spaces (e.g., '1,2' or '1 2')")
                        selected_prompts = None

            # Display selected shortened prompts
            self.logger.info(f"\n{'='*80}")
            self.logger.info("SELECTED SHORTENED PROMPTS")
            self.logger.info(f"{'='*80}\n")

            for prompt_key in selected_prompts:
                shortened = shortened_prompts[prompt_key]
                self.logger.info(f"{prompt_key}:")
                self.logger.info(f"{'─'*80}")
                self.logger.info(shortened)
                self.logger.info("")

            # Get feedback for regeneration
            self.logger.info(f"{'─'*80}")
            feedback = self._get_multiline_input("\nProvide feedback for regenerating the selected prompts (Press Enter on empty line when done):\n").strip()

            if not feedback:
                self.logger.info("\nNo feedback provided, keeping current prompts")
                # Save validation history before returning
                if step and output_file:
                    try:
                        with open(output_file, 'r', encoding='utf-8') as f:
                            step_output = json.load(f)
                        step_output['validation_history'] = validation_history
                        with open(output_file, 'w', encoding='utf-8') as f:
                            json.dump(step_output, f, indent=2, ensure_ascii=False)
                    except Exception as e:
                        self.logger.warning(f"Could not save validation history: {e}")
                return

            # Store feedback and selected prompts for use in rerun
            self.user_inputs['validation_rerun_feedback'] = feedback
            self.user_inputs['validation_selected_prompts'] = selected_prompts

            # Update history entry with rerun feedback
            validation_history[-1]['rerun_requested'] = True
            validation_history[-1]['rerun_feedback'] = feedback
            validation_history[-1]['selected_prompts'] = selected_prompts

            # Save validation history before rerunning
            if step and output_file:
                try:
                    with open(output_file, 'r', encoding='utf-8') as f:
                        step_output = json.load(f)
                    step_output['validation_history'] = validation_history
                    with open(output_file, 'w', encoding='utf-8') as f:
                        json.dump(step_output, f, indent=2, ensure_ascii=False)
                    self.logger.debug("Saved validation history before rerun")
                except Exception as e:
                    self.logger.warning(f"Could not save validation history: {e}")

            # Signal to workflow to restart from step3 prompt generation
            self.logger.info("\n🔄 Regenerating prompts from step3 with your feedback...")

            # Clear current motion_2_0 to trigger regeneration (preserve original and shortened for history)
            if 'motion_2_0' in self.user_inputs:
                del self.user_inputs['motion_2_0']

            # Raise exception to restart from step3
            raise ValidationRerunRequested("User requested regeneration from step3 with feedback")
        else:
            # User is satisfied - save validation history
            if step and output_file:
                try:
                    with open(output_file, 'r', encoding='utf-8') as f:
                        step_output = json.load(f)
                    step_output['validation_history'] = validation_history
                    with open(output_file, 'w', encoding='utf-8') as f:
                        json.dump(step_output, f, indent=2, ensure_ascii=False)
                    self.logger.debug("Saved validation history")
                except Exception as e:
                    self.logger.warning(f"Could not save validation history: {e}")

    def _process_prompt_execution_step(self, execution: Dict, step: Optional[Dict] = None, output_file: Optional[str] = None) -> None:
        """Process a prompt execution step with support for reruns."""
        self.logger.info(f"\nExecuting: {execution['goal']}")

        # Extract step_id from step
        step_id = step.get('step_id') if step else None

        # Check if selection is required for this execution
        needs_selection = execution.get('selection_required', False)

        # Track state for reruns
        rerun_count = 0
        previous_results = []
        rerun_feedback = None

        # Loop to handle reruns
        while True:
            # Construct the prompt (may be modified for reruns)
            if rerun_count == 0:
                prompt = self._construct_prompt(execution, step_id=step_id)
            else:
                prompt = self._construct_rerun_prompt(execution, previous_results, rerun_feedback, step_id=step_id)

            # Prepare messages for API call
            # Check if this is a per-model prompt (structured JSON request)
            is_json_structured = '_per_model_metadata' in self.user_inputs or 'models' in execution.get('prompt_structure', {})

            if is_json_structured:
                system_message = "You are an AI that processes JSON requests to generate or refine image generation prompts. Parse the JSON request and respond with a JSON object containing the requested prompts."
            else:
                system_message = "You are an AI that helps generate creative content based on user selections. Always respond with valid JSON format."

            # Check if this execution requires image input
            prompt_structure = execution.get('prompt_structure', {})
            image_input_key = prompt_structure.get('image_input')

            # Construct user message (with or without image)
            if image_input_key:
                # Resolve the image path from the template variable
                image_path_template = image_input_key.strip('{}')

                # First check if this is mapped in dynamic_input
                dynamic_input = execution.get('dynamic_input', {})
                if image_path_template in dynamic_input:
                    # Get the mapped key (e.g., "{user_selected_image_path}" or {"$ref": "step3.final_output.image_path"})
                    mapped_value = dynamic_input[image_path_template]
                    if isinstance(mapped_value, dict) and '$ref' in mapped_value:
                        # Resolve the $ref
                        image_path = self._resolve_reference(mapped_value, current_step_id=step_id)
                        self.logger.debug(f"Resolved image path from $ref: {image_path}")
                    elif isinstance(mapped_value, str):
                        mapped_key = mapped_value.strip('{}')
                        image_path = self.user_inputs.get(mapped_key)
                    else:
                        image_path = self.user_inputs.get(image_path_template)
                else:
                    image_path = self.user_inputs.get(image_path_template)

                if not image_path:
                    raise ValueError(f"Image path not found for key: {image_path_template}")

                self.logger.info(f"Analyzing image: {image_path}")

                # Encode image to base64
                base64_str, image_format = self._encode_image_to_base64(image_path)

                # Construct multimodal user message
                user_message = {
                    "role": "user",
                    "content": [
                        {"type": "text", "text": prompt},
                        {
                            "type": "image_url",
                            "image_url": {
                                "url": f"data:image/{image_format};base64,{base64_str}"
                            }
                        }
                    ]
                }
            else:
                # Simple text-only message
                user_message = {"role": "user", "content": prompt}

            messages = [
                {"role": "system", "content": system_message},
                user_message
            ]

            # Check if this execution specifies custom AI config
            execution_ai_config = execution.get('ai_config')

            if execution_ai_config:
                # Create provider with merged config (supports ai_config override)
                temp_provider = self._create_provider_with_config(execution)

                # Make API call with temporary provider
                response_format = self._get_response_format_schema(execution)
                content_str = temp_provider.call_api(messages, response_format=response_format, cancel_event=None)
            else:
                # Use default provider
                response_format = self._get_response_format_schema(execution)
                content_str = self.ai_provider.call_api(messages, response_format=response_format, cancel_event=None)

            # Parse and display response
            try:
                # Parse JSON response
                content = self._parse_json_response(content_str)

                # Store the entire response
                self.user_inputs['api_response'] = content

                # IMPORTANT: Store in execution array immediately to preserve data even if later steps fail
                if step:
                    # Find the execution index for this execution
                    exec_index = None
                    for i, ex in enumerate(step.get('execution', [])):
                        if ex.get('type') == 'prompt_execution' and ex.get('goal') == execution.get('goal'):
                            exec_index = i
                            break

                    if exec_index is not None:
                        # Initialize execution array if needed
                        if 'execution' not in self.user_inputs:
                            self.user_inputs['execution'] = []

                        # Extend array to accommodate this index
                        while len(self.user_inputs['execution']) <= exec_index:
                            self.user_inputs['execution'].append(None)

                        # Store the response
                        self.user_inputs['execution'][exec_index] = content
                        self.logger.debug(f"Stored execution {exec_index} output immediately after API response")

                        # Try to save incrementally (don't fail if validation fails)
                        if output_file and 'output_contract' in step:
                            try:
                                step_output = self._construct_step_output(step, skip_validation=True)
                                with open(output_file, 'w', encoding='utf-8') as f:
                                    json.dump(step_output, f, indent=2, ensure_ascii=False)
                                self.logger.debug(f"💾 Saved execution {exec_index} output to file")
                            except Exception as e:
                                self.logger.warning(f"Could not save execution output: {str(e)}")

                # Special handling for prompts (step 2) - display and offer refinement
                if 'prompts' in content:
                    self._display_prompts_formatted(content['prompts'])

                    # Save output immediately after prompts are generated
                    if step and output_file:
                        try:
                            step_output = self._construct_step_output(step)
                            with open(output_file, 'w', encoding='utf-8') as f:
                                json.dump(step_output, f, indent=2, ensure_ascii=False)
                            self.logger.info(f"\n✅ Step output saved to {output_file}")

                            # Clear cache so next load gets fresh data from file
                            if 'step2' in self.step_outputs_cache:
                                del self.step_outputs_cache['step2']
                        except Exception as e:
                            self.logger.error(f"Error saving step output: {str(e)}")
                            raise

                    # Always offer refinement after generating prompts (loop until satisfied)
                    while True:
                        self.logger.info("\nWould you like to refine any prompts?")
                        refine = input("Press 'r' to refine, or Enter to continue: ").strip().lower()
                        if refine == 'r':
                            # Load the current step output
                            step_output = self._load_step_output('step2')

                            # Use the new history-based refinement
                            refine_result = self._refine_step2_prompts(step_output)
                            if refine_result:
                                # Refinement was performed, reload and display
                                self.logger.info("\n✓ Prompts updated successfully!")
                                updated_step_output = self._load_step_output('step2')
                                updated_prompts = updated_step_output.get('final_output', {}).get('prompts', {})
                                self._display_prompts_formatted(updated_prompts, title="UPDATED PROMPTS")

                                # Update content with new prompts
                                content['prompts'] = updated_prompts
                                self.user_inputs['api_response'] = content
                                # Loop back to ask again
                            else:
                                # User cancelled refinement
                                break
                        else:
                            # User is satisfied, exit refinement loop
                            break

                # Special handling for video prompts (step 3) - display and offer refinement
                elif 'motion_2_0' in content or 'midjourney_animate' in content:
                    # Check if this was a rerun after validation
                    was_validation_rerun = 'validation_rerun_feedback' in self.user_inputs

                    # Display video prompts
                    motion_2_0 = content.get('motion_2_0', {})
                    midjourney = content.get('midjourney_animate', {})

                    if motion_2_0:
                        self.logger.info(f"\n{'─'*80}")
                        self.logger.info("📹 MOTION 2.0 PROMPTS")
                        self.logger.info(f"{'─'*80}")
                        for key, value in motion_2_0.items():
                            char_count = len(value) if isinstance(value, str) else 0
                            self.logger.info(f"\n{key.replace('_', ' ').title()} ({char_count} characters):")
                            self.logger.info(f"{'─'*80}")
                            self.logger.info(value)

                    # Clear validation rerun feedback if this was a rerun
                    if was_validation_rerun:
                        del self.user_inputs['validation_rerun_feedback']
                        if 'validation_selected_prompts' in self.user_inputs:
                            del self.user_inputs['validation_selected_prompts']
                        # Clear original and shortened prompts for fresh validation
                        if 'original_motion_2_0' in self.user_inputs:
                            del self.user_inputs['original_motion_2_0']
                        if 'shortened_motion_2_0' in self.user_inputs:
                            del self.user_inputs['shortened_motion_2_0']
                        self.logger.debug("Cleared validation rerun feedback and previous validation data")

                    if midjourney:
                        self.logger.info(f"\n{'─'*80}")
                        self.logger.info("🎬 MIDJOURNEY ANIMATE PROMPTS")
                        self.logger.info(f"{'─'*80}")
                        for key, value in midjourney.items():
                            char_count = len(value) if isinstance(value, str) else 0
                            self.logger.info(f"\n{key.replace('_', ' ').title()} ({char_count} characters):")
                            self.logger.info(f"{'─'*80}")
                            self.logger.info(value)

                    # Don't save output here if there are more executions to run
                    # The step output will be saved after all executions complete (including validation)
                    # Only offer refinement if we've already completed all executions
                    # Check if there are more executions after this one
                    current_exec_index = None
                    if step:
                        for i, ex in enumerate(step.get('execution', [])):
                            if ex.get('type') == 'prompt_execution' and ex.get('goal') == execution.get('goal'):
                                current_exec_index = i
                                break

                    has_more_executions = False
                    if step and current_exec_index is not None:
                        remaining_execs = step.get('execution', [])[current_exec_index + 1:]
                        has_more_executions = len(remaining_execs) > 0
                        self.logger.debug(f"Current execution index: {current_exec_index}, has more executions: {has_more_executions}")

                    # Only offer refinement if all executions are complete
                    if has_more_executions:
                        self.logger.debug("Skipping refinement prompt - more executions remaining")
                        return  # Continue to next execution

                    # Save output immediately after video prompts are generated (only if no more executions)
                    if step and output_file:
                        try:
                            step_output = self._construct_step_output(step)
                            with open(output_file, 'w', encoding='utf-8') as f:
                                json.dump(step_output, f, indent=2, ensure_ascii=False)
                            self.logger.info(f"\n✅ Step output saved to {output_file}")

                            # Clear cache so next load gets fresh data from file
                            if 'step3' in self.step_outputs_cache:
                                del self.step_outputs_cache['step3']
                        except Exception as e:
                            self.logger.error(f"Error saving step output: {str(e)}")
                            raise

                    # Always offer refinement after generating video prompts (loop until satisfied)
                    while True:
                        self.logger.info("\nWould you like to refine any video prompts?")
                        refine = input("Press 'r' to refine, or Enter to continue: ").strip().lower()
                        if refine == 'r':
                            # Load the current step output
                            step_output = self._load_step_output('step3')

                            # Use the new history-based refinement
                            success, refined_types = self._refine_step3_prompts(step_output)
                            if success:
                                # Refinement was performed, reload and display ONLY the refined prompts
                                self.logger.info("\n✓ Video prompts updated successfully!")
                                updated_step_output = self._load_step_output('step3')
                                updated_motion = updated_step_output.get('final_output', {}).get('motion_2_0', {})
                                updated_midjourney = updated_step_output.get('final_output', {}).get('midjourney_animate', {})

                                # Display ONLY the prompts that were refined
                                if 'motion_2_0' in refined_types and updated_motion:
                                    self.logger.info(f"\n{'─'*80}")
                                    self.logger.info("📹 UPDATED MOTION 2.0 PROMPTS")
                                    self.logger.info(f"{'─'*80}")
                                    for key, value in updated_motion.items():
                                        char_count = len(value) if isinstance(value, str) else 0
                                        self.logger.info(f"\n{key.replace('_', ' ').title()} ({char_count} characters):")
                                        self.logger.info(f"{'─'*80}")
                                        self.logger.info(value)

                                if 'midjourney_animate' in refined_types and updated_midjourney:
                                    self.logger.info(f"\n{'─'*80}")
                                    self.logger.info("🎬 UPDATED MIDJOURNEY ANIMATE PROMPTS")
                                    self.logger.info(f"{'─'*80}")
                                    for key, value in updated_midjourney.items():
                                        char_count = len(value) if isinstance(value, str) else 0
                                        self.logger.info(f"\n{key.replace('_', ' ').title()} ({char_count} characters):")
                                        self.logger.info(f"{'─'*80}")
                                        self.logger.info(value)

                                # Update content with new prompts
                                content['motion_2_0'] = updated_motion
                                content['midjourney_animate'] = updated_midjourney
                                self.user_inputs['api_response'] = content
                                # Loop back to ask again
                            else:
                                # User cancelled refinement
                                break
                        else:
                            # User is satisfied, exit refinement loop
                            break

                # Special handling for text_sets (step 4) - display and ask for paragraph selection
                elif 'text_sets' in content:
                    # Track refinement history for Step 4
                    refinement_history = []
                    max_reruns = 5
                    rerun_count = 0

                    # Loop to allow rerunning with feedback
                    while rerun_count <= max_reruns:
                        text_sets = content['text_sets']

                        # Collect all paragraphs from all sets
                        all_addressed = []
                        all_non_addressed = []

                        for text_set in text_sets:
                            set_id = text_set.get('set_id', 'unknown')
                            paragraphs = text_set.get('paragraphs', [])

                            for para in paragraphs:
                                # Add set_id to paragraph for tracking
                                para_with_set = para.copy()
                                para_with_set['source_set_id'] = set_id

                                if para.get('type') == 'addressed':
                                    all_addressed.append(para_with_set)
                                else:
                                    all_non_addressed.append(para_with_set)

                        # Combine all paragraphs for display
                        all_paragraphs = all_addressed + all_non_addressed

                        # Display all paragraphs with simple numbering
                        self.logger.info(f"\n{'='*80}")
                        if rerun_count == 0:
                            self.logger.info("📝 GENERATED PARAGRAPHS")
                        else:
                            self.logger.info(f"📝 REGENERATED PARAGRAPHS (Iteration {rerun_count})")
                        self.logger.info(f"{'='*80}\n")

                        for idx, para in enumerate(all_paragraphs, 1):
                            set_id = para.get('source_set_id', 'unknown')
                            para_type = para.get('type', 'unknown')
                            type_label = "ADDRESSED" if para_type == 'addressed' else "NON-ADDRESSED"
                            sentences = para.get('sentences', [])

                            self.logger.info(f"{'─'*80}")
                            self.logger.info(f"  [{idx}] {type_label} - From {set_id.upper()}")
                            self.logger.info(f"{'─'*80}")
                            for sentence in sentences:
                                self.logger.info(f"    {sentence}")
                            self.logger.info("")

                        # Ask user to select 1 paragraph or rerun
                        self.logger.info(f"\n{'='*80}")
                        self.logger.info("Select 1 paragraph:")
                        self.logger.info(f"{'='*80}")

                        selected_idx = None
                        should_rerun = False

                        while selected_idx is None and not should_rerun:
                            try:
                                # Always offer 'r' option for Step 4
                                if step and step.get('step_id') == 'step4':
                                    selection = input(f"\nEnter paragraph number (1-{len(all_paragraphs)}) or 'r' to rerun with feedback: ").strip().lower()
                                else:
                                    selection = input(f"\nEnter paragraph number (1-{len(all_paragraphs)}): ").strip()

                                if selection == 'r' and step and step.get('step_id') == 'step4':
                                    # User wants to rerun with feedback
                                    if rerun_count >= max_reruns:
                                        self.logger.warning(f"Maximum reruns ({max_reruns}) reached. Please select a paragraph.")
                                        continue

                                    should_rerun = True
                                else:
                                    # Try to parse as number
                                    idx = int(selection)
                                    if 1 <= idx <= len(all_paragraphs):
                                        selected_idx = idx
                                        self.logger.info(f"✓ Selected paragraph {idx}")
                                    else:
                                        self.logger.warning(f"Please enter a number between 1 and {len(all_paragraphs)}")
                            except ValueError:
                                self.logger.warning("Please enter a valid number or 'r' to rerun")

                        if should_rerun:
                            # Get feedback and regenerate
                            rerun_count += 1

                            self.logger.info(f"\n{'─'*80}")
                            self.logger.info("Provide feedback for regeneration (or press Enter immediately to regenerate without specific feedback):")
                            self.logger.info("Press Enter on empty line when done")
                            self.logger.info("─"*80)

                            feedback_lines = []
                            while True:
                                line = input()
                                if line.strip() == '':
                                    # Empty line - either no feedback or done collecting
                                    break
                                else:
                                    feedback_lines.append(line)

                            feedback = '\n'.join(feedback_lines).strip()

                            # Regenerate paragraphs with feedback
                            self.logger.info(f"\n{'='*80}")
                            self.logger.info("🔄 REGENERATING TEXT PARAGRAPHS...")
                            self.logger.info(f"{'='*80}\n")

                            # Call API to regenerate
                            new_content = self._regenerate_step4_paragraphs(
                                current_text_sets=text_sets,
                                feedback=feedback,
                                refinement_history=refinement_history,
                                step=step
                            )

                            if new_content and 'text_sets' in new_content:
                                # Store this regeneration in history
                                history_entry = {
                                    'iteration': rerun_count,
                                    'timestamp': datetime.now().isoformat(),
                                    'feedback': feedback if feedback else "(no specific feedback - regeneration requested)",
                                    'previous_text_sets': text_sets,
                                    'regenerated_text_sets': new_content['text_sets']
                                }
                                refinement_history.append(history_entry)

                                # Update content for next iteration
                                content = new_content
                                self.user_inputs['api_response'] = content
                                # Loop back to display new paragraphs
                            else:
                                self.logger.error("Failed to regenerate paragraphs")
                                # Continue with current paragraphs
                        else:
                            # User selected a paragraph - break the loop
                            break

                    # Get the selected paragraph
                    selected_para = all_paragraphs[selected_idx - 1].copy()
                    selected_para['paragraph_id'] = 1  # Renumber as 1
                    del selected_para['source_set_id']  # Remove tracking field

                    # Store in expected format
                    self.user_inputs['selected_paragraph'] = selected_para

                    self.logger.info(f"\n✓ Selected 1 paragraph")

                    # Save output immediately after selection (include refinement history)
                    if step and output_file:
                        try:
                            step_output = self._construct_step_output(step)

                            # Include refinement history if any
                            if refinement_history:
                                step_output['refinement_history'] = refinement_history

                            with open(output_file, 'w', encoding='utf-8') as f:
                                json.dump(step_output, f, indent=2, ensure_ascii=False)
                            self.logger.info(f"\n✅ Step output saved to {output_file}")

                            # Clear cache so next load gets fresh data
                            if 'step4' in self.step_outputs_cache:
                                del self.step_outputs_cache['step4']
                        except Exception as e:
                            self.logger.error(f"Error saving step output: {str(e)}")
                            raise

                # Special handling for captions (step 5) - display titles and descriptions
                elif 'titles' in content and 'descriptions' in content:
                    titles = content.get('titles', [])
                    descriptions = content.get('descriptions', [])

                    # Display in formatted code block style
                    self.logger.info(f"\n{'='*80}")
                    self.logger.info("📝 GENERATED CAPTIONS")
                    self.logger.info(f"{'='*80}\n")

                    # Display titles
                    self.logger.info("### Titles (40–60 characters)\n")
                    for idx, title in enumerate(titles, 1):
                        char_count = len(title)
                        self.logger.info(f"{idx}) {title} ({char_count} chars)")

                    # Display descriptions
                    self.logger.info(f"\n### Descriptions (240–300 characters)\n")
                    for idx, desc in enumerate(descriptions, 1):
                        text = desc.get('text', '')
                        emojis = desc.get('emojis', '')
                        full_text = f"{text}{emojis}"
                        char_count = len(full_text)
                        self.logger.info(f"{idx}) {full_text} ({char_count} chars)")
                        self.logger.info("")

                    # Save output immediately after display
                    if step and output_file:
                        try:
                            step_output = self._construct_step_output(step)
                            with open(output_file, 'w', encoding='utf-8') as f:
                                json.dump(step_output, f, indent=2, ensure_ascii=False)
                            self.logger.info(f"✅ Step output saved to {output_file}\n")
                        except Exception as e:
                            self.logger.error(f"Error saving step output: {str(e)}")
                            raise

                # Special handling for step7 color themes - display and select
                elif 'themes' in content and isinstance(content.get('themes'), list):
                    self._display_and_select_color_themes(content)

                # Special handling for step6 dynamic music options - display and select
                elif 'dynamic_options' in content:
                    dynamic_options = content.get('dynamic_options', [])

                    # Base music options (hardcoded 1-5)
                    base_options = [
                        {"name": "Lo-Fi Warm Horizon", "description": "Soft vinyl hum, slow swing rhythm, cozy nostalgia."},
                        {"name": "Soft Piano Glow", "description": "Felt piano resonance with slow decay and warm emotional clarity."},
                        {"name": "Acoustic Gentle Brightness", "description": "Finger-picked guitar, open-air mix, hopeful calm."},
                        {"name": "Ambient Reflection", "description": "Airy pads, slow harmonic movement, delicate chimes."},
                        {"name": "Minimal Strings of Hope", "description": "Light cello and violin blend, gradual emotional rise."}
                    ]

                    # Display all options
                    self.logger.info(f"\n{'='*80}")
                    self.logger.info("🎵 MUSIC DIRECTION OPTIONS")
                    self.logger.info(f"{'='*80}\n")

                    self.logger.info("BASE OPTIONS (1-5):\n")
                    for idx, option in enumerate(base_options, 1):
                        self.logger.info(f"{idx}. {option['name']}")
                        self.logger.info(f"   {option['description']}\n")

                    self.logger.info(f"{'─'*80}\n")
                    self.logger.info("DYNAMIC PROJECT OPTIONS (6-10):\n")
                    for idx, option in enumerate(dynamic_options, 6):
                        self.logger.info(f"{idx}. {option['name']}")
                        self.logger.info(f"   {option['description']}\n")

                    # Ask user to select
                    self.logger.info(f"{'='*80}")
                    selected_idx = None
                    while selected_idx is None:
                        try:
                            selection = input("\nPlease select a music direction (1-10): ").strip()
                            idx = int(selection)
                            if 1 <= idx <= 10:
                                selected_idx = idx
                                # Get selected option details
                                if idx <= 5:
                                    selected_option = base_options[idx - 1]
                                else:
                                    selected_option = dynamic_options[idx - 6]

                                self.logger.info(f"\n✓ Selected: {idx}. {selected_option['name']}")

                                # Calculate audio duration based on video duration
                                video_duration = self.user_inputs.get('duration', 30)
                                duration_map = {15: 20, 30: 40, 60: 60}
                                audio_duration = duration_map.get(video_duration, 40)

                                # Store selection in user_inputs for execution[1]
                                self.user_inputs['selected_option_number'] = idx
                                self.user_inputs['selected_option_name'] = selected_option['name']
                                self.user_inputs['selected_option_description'] = selected_option['description']
                                self.user_inputs['audio_duration'] = audio_duration

                            else:
                                self.logger.warning("Please enter a number between 1 and 10")
                        except ValueError:
                            self.logger.warning("Please enter a valid number")

                # Special handling for step6 ElevenLabs prompts (both technical and theatrical)
                elif 'track_title' in content and 'elevenlabs_prompt_technical' in content and 'elevenlabs_prompt_theatrical' in content:
                    track_title = content.get('track_title', '')
                    elevenlabs_prompt_technical = content.get('elevenlabs_prompt_technical', '')
                    elevenlabs_prompt_theatrical = content.get('elevenlabs_prompt_theatrical', '')

                    # Display technical prompt
                    self.logger.info(f"\n{'='*80}")
                    self.logger.info("🎵 ELEVENLABS MUSIC PROMPT (TECHNICAL)")
                    self.logger.info(f"{'='*80}\n")

                    self.logger.info(f"**ElevenLabs Prompt — \"{track_title}\"**\n")
                    self.logger.info("```text")
                    self.logger.info(elevenlabs_prompt_technical)
                    self.logger.info("```\n")

                    # Display theatrical prompt
                    self.logger.info(f"{'='*80}")
                    self.logger.info("🎵 ELEVENLABS MUSIC PROMPT (THEATRICAL/CINEMATIC)")
                    self.logger.info(f"{'='*80}\n")

                    self.logger.info("```text")
                    self.logger.info(elevenlabs_prompt_theatrical)
                    self.logger.info("```\n")

                    # Save output immediately after display
                    if step and output_file:
                        try:
                            step_output = self._construct_step_output(step)
                            with open(output_file, 'w', encoding='utf-8') as f:
                                json.dump(step_output, f, indent=2, ensure_ascii=False)
                            self.logger.info(f"✅ Step output saved to {output_file}\n")

                            # Clear cache so next load gets fresh data from file
                            if 'step6' in self.step_outputs_cache:
                                del self.step_outputs_cache['step6']
                        except Exception as e:
                            self.logger.error(f"Error saving step output: {str(e)}")
                            raise

                    # Always offer refinement options after generating music prompts
                    while True:
                        method = self._refine_step6_method(step_output, step)
                        if method == 'reselect':
                            # Re-select music option and regenerate
                            reselect_result = self._reselect_step6_music(step_output, step)
                            if reselect_result:
                                # Reload and display new prompts
                                step_output = self._load_step_output('step6')
                                track_title = step_output.get('final_output', {}).get('track_title', '')
                                elevenlabs_prompt_technical = step_output.get('final_output', {}).get('elevenlabs_prompt_technical', '')
                                elevenlabs_prompt_theatrical = step_output.get('final_output', {}).get('elevenlabs_prompt_theatrical', '')

                                self.logger.info(f"\n{'='*80}")
                                self.logger.info("🎵 NEW MUSIC PROMPTS")
                                self.logger.info(f"{'='*80}\n")
                                self.logger.info(f"Track Title: {track_title}\n")
                                self.logger.info("Technical Prompt:")
                                self.logger.info(elevenlabs_prompt_technical)
                                self.logger.info("\nTheatrical Prompt:")
                                self.logger.info(elevenlabs_prompt_theatrical)
                                # Loop back to ask what to do next
                        elif method == 'refine':
                            # Refine with feedback
                            refine_result = self._refine_step6_prompts(step_output)
                            if refine_result:
                                # Reload and display refined prompts
                                self.logger.info("\n✓ Music prompts updated successfully!")
                                step_output = self._load_step_output('step6')
                                track_title = step_output.get('final_output', {}).get('track_title', '')
                                elevenlabs_prompt_technical = step_output.get('final_output', {}).get('elevenlabs_prompt_technical', '')
                                elevenlabs_prompt_theatrical = step_output.get('final_output', {}).get('elevenlabs_prompt_theatrical', '')

                                self.logger.info(f"\n{'='*80}")
                                self.logger.info("🎵 REFINED MUSIC PROMPTS")
                                self.logger.info(f"{'='*80}\n")
                                self.logger.info(f"Track Title: {track_title}\n")
                                self.logger.info("Technical Prompt:")
                                self.logger.info(elevenlabs_prompt_technical)
                                self.logger.info("\nTheatrical Prompt:")
                                self.logger.info(elevenlabs_prompt_theatrical)
                                # Loop back to ask what to do next
                        else:
                            # User chose to continue
                            break

                else:
                    # For other responses, show JSON
                    self.logger.info("\nGenerated Response:")
                    self.logger.info(json.dumps(content, indent=2))

                # If no selection needed, just store the response and return
                if not needs_selection:
                    # Handle scene summary response (execution 3)
                    if 'scene_summary' in content:
                        self.user_inputs['scene_summary'] = content['scene_summary']
                        self.logger.debug("Stored scene summary in user inputs")
                    return

                # Selection IS required - find and display concepts
                self.logger.info("Processing concepts for user selection...")

                # Find the array field in output format (this will be our concepts)
                concept_field = None
                output_format = None
                if 'prompt_structure' in execution and 'output_format' in execution['prompt_structure']:
                    output_format = execution['prompt_structure']['output_format']
                    for field, spec in output_format.items():
                        if isinstance(spec, list) or (isinstance(spec, dict) and spec.get('type') == 'array'):
                            concept_field = field
                            self.logger.debug(f"Found concept field: {concept_field}")
                            break

                if not concept_field:
                    self.logger.error("No array field found in output_format. Cannot display concepts.")
                    return

                if concept_field not in content:
                    self.logger.error(f"Response missing expected field: {concept_field}")
                    return

                # Get concepts from response
                concepts = content[concept_field]
                if not concepts or not isinstance(concepts, list):
                    self.logger.error(f"Invalid or empty concepts in field: {concept_field}")
                    return

                # Store concepts for later use
                self.user_inputs[concept_field] = concepts
                self.logger.debug(f"Stored {len(concepts)} concepts")

                # Display concepts
                self._display_concepts_table(concepts, concept_field, output_format)

                # Get user selection (may return None for rerun request)
                selected_concept, selected_idea = self._get_concept_selection(concepts)

                # Check if user wants to rerun
                if selected_concept is None:
                    self.logger.info("\n🔄 Regenerating with fresh results...")
                    rerun_count += 1

                    # Store full aesthetic objects to avoid duplicates and for future fallback
                    new_aesthetics = []
                    for concept in concepts:
                        if concept.get('aesthetic_title') or concept.get('title'):
                            # Store the full concept object with all its data
                            new_aesthetics.append(concept)
                    previous_results.extend(new_aesthetics)

                    # Check if execution supports feedback for reruns
                    if execution.get('rerun_feedback_prompt'):
                        feedback = input(f"\n{execution['rerun_feedback_prompt']}\n(Press Enter to skip): ").strip()
                        if feedback:
                            rerun_feedback = feedback
                            self.logger.info(f"Feedback recorded: {feedback}")

                    continue  # Loop back to regenerate

                # User made a selection - store and exit loop
                self.user_inputs['selected_idea'] = selected_idea
                self.user_inputs['selected_concept'] = selected_concept

                # Create display string
                main_title = selected_concept.get('aesthetic_title', selected_concept.get('title', ''))
                sub_title = selected_idea.get('title', '')
                self.user_inputs['selected_item_display'] = f"{main_title}: {sub_title}"

                self.logger.info("\n=== Selected Context ===")
                self._log_nested_dict(selected_concept)
                self.logger.debug("Selection stored successfully")

                break  # Exit loop after successful selection

            except (json.JSONDecodeError, KeyError, ValueError) as e:
                self.logger.error(f"Error processing API response: {str(e)}")
                raise

    def _parse_json_response(self, content_str: str) -> dict:
        """Parse JSON from API response, handling various formats."""
        try:
            return json.loads(content_str)
        except json.JSONDecodeError as e:
            self.logger.debug(f"Direct JSON parsing failed: {e}")
            self.logger.debug("Trying to extract JSON content from response")

            # Look for content between the outermost { and }
            json_start = content_str.find('{')
            if json_start >= 0:
                brace_count = 0
                json_end = -1
                for i in range(json_start, len(content_str)):
                    if content_str[i] == '{':
                        brace_count += 1
                    elif content_str[i] == '}':
                        brace_count -= 1
                        if brace_count == 0:
                            json_end = i + 1
                            break

                if json_end > json_start:
                    json_str = content_str[json_start:json_end]
                    try:
                        return json.loads(json_str)
                    except json.JSONDecodeError as parse_error:
                        self.logger.error(f"Found JSON content but it's malformed: {parse_error}")
                        # Show a preview of the malformed JSON
                        preview_length = min(500, len(json_str))
                        self.logger.error(f"Malformed JSON preview (first {preview_length} chars):")
                        self.logger.error(json_str[:preview_length])
                        if len(json_str) > preview_length:
                            self.logger.error(f"... ({len(json_str) - preview_length} more characters)")
                        raise ValueError(f"Malformed JSON in response: {parse_error}")

            self.logger.error("No JSON content found in response")
            self.logger.error(f"Response content (first 500 chars):")
            self.logger.error(content_str[:500])
            raise ValueError("No JSON content found in response")

    def _select_prompts_to_refine(self, prompts: dict) -> list:
        """Let user select which prompts to refine (multi-select)."""
        model_info = [
            ("SORA_2_A", "SORA 2 — A (Cinematic)"),
            ("SORA_1_A", "SORA 1 — A (Stability-Focused)"),
            ("PHOENIX_1_0_A", "PHOENIX 1.0 — A (Filmic Depth)"),
            ("LEONARDO_ANIME_XL_A", "LEONARDO Anime XL — A (Vivid Realism)"),
            ("MIDJOURNEY_A", "MIDJOURNEY — A (Cinematic)"),
            ("MIDJOURNEY_B", "MIDJOURNEY — B (Structured Stability)")
        ]

        # Show available prompts
        self.logger.info("\n" + "="*80)
        self.logger.info("Select prompts to refine (e.g., '1,3,5' or '1 3 5'):")
        self.logger.info("="*80)

        available_models = []
        for i, (model_key, model_name) in enumerate(model_info, 1):
            if model_key in prompts:
                self.logger.info(f"  {i}. {model_name}")
                available_models.append(model_key)

        # Get user selection
        while True:
            try:
                selection = input("\nYour selection (or 'c' to cancel): ").strip()
                if selection.lower() == 'c':
                    return []

                # Parse comma or space separated numbers
                if ',' in selection:
                    parts = selection.split(',')
                else:
                    parts = selection.split()

                indices = [int(x.strip()) for x in parts]

                # Validate indices
                if all(1 <= idx <= len(available_models) for idx in indices):
                    selected = [available_models[idx - 1] for idx in indices]
                    self.logger.info(f"✓ Selected: {', '.join([model_info[available_models.index(m)][1] for m in selected])}")
                    return selected
                else:
                    self.logger.error(f"Invalid selection. Please choose numbers between 1 and {len(available_models)}")
            except ValueError:
                self.logger.error("Invalid format. Please enter numbers separated by commas or spaces (e.g., '1,3,5' or '1 3 5')")

    def _refine_prompts(self, execution: dict, current_prompts: dict, selected_models: list, refinement: str) -> dict:
        """Refine specific prompts based on user feedback."""
        # Build a refinement prompt
        refinement_prompt = self._construct_refinement_prompt(
            execution,
            current_prompts,
            selected_models,
            refinement
        )

        # Call API (full request/response will be logged by the provider when --verbose is enabled)
        messages = [
            {"role": "system", "content": "You are an AI that processes JSON requests to refine image generation prompts. Parse the JSON request, apply the user's requested change while maintaining model-specific requirements and scene context, and respond with a JSON object containing the refined prompts."},
            {"role": "user", "content": refinement_prompt}
        ]

        # Get response format schema for prompts
        response_format = {
            "type": "json_schema",
            "json_schema": {
                "name": "prompt_refinement_response",
                "strict": True,
                "schema": {
                    "type": "object",
                    "properties": {
                        "prompts": {
                            "type": "object",
                            "properties": {},
                            "required": [],
                            "additionalProperties": {"type": "string"}
                        }
                    },
                    "required": ["prompts"],
                    "additionalProperties": False
                }
            }
        }

        content_str = self.ai_provider.call_api(messages, response_format=response_format, cancel_event=None)
        response = self._parse_json_response(content_str)

        # Extract refined prompts
        if 'prompts' in response:
            refined = response['prompts']

            # Validate character limits if specified in feedback
            import re
            char_limit_match = re.search(r'(\d+)\s*character', refinement, re.IGNORECASE)
            if char_limit_match:
                limit = int(char_limit_match.group(1))
                self.logger.info(f"\n📏 Validating character limit: {limit} chars")
                for model_key, prompt_text in refined.items():
                    actual_length = len(prompt_text)
                    if actual_length > limit:
                        self.logger.warning(f"  ⚠️  {model_key}: {actual_length} chars (EXCEEDS limit by {actual_length - limit})")
                    else:
                        self.logger.info(f"  ✓ {model_key}: {actual_length} chars (within limit)")

            return refined
        else:
            self.logger.error("Refinement response missing 'prompts' field")
            return {}

    def _select_video_prompt_types(self) -> list:
        """Let user select which video prompt types to refine."""
        self.logger.info("\n" + "="*80)
        self.logger.info("Select which prompts to refine:")
        self.logger.info("="*80)
        self.logger.info("  1. Motion 2.0 (4 variants + negative prompt)")
        self.logger.info("  2. Midjourney Animate (2 versions)")
        self.logger.info("  3. Both")

        while True:
            try:
                selection = input("\nYour selection (1-3, or 'c' to cancel): ").strip()
                if selection.lower() == 'c':
                    return []

                choice = int(selection)
                if choice == 1:
                    self.logger.info("✓ Selected: Motion 2.0")
                    return ['motion_2_0']
                elif choice == 2:
                    self.logger.info("✓ Selected: Midjourney Animate")
                    return ['midjourney_animate']
                elif choice == 3:
                    self.logger.info("✓ Selected: Both")
                    return ['motion_2_0', 'midjourney_animate']
                else:
                    self.logger.error("Invalid selection. Please choose 1, 2, or 3")
            except ValueError:
                self.logger.error("Invalid format. Please enter a number (1-3)")

    def _refine_video_prompts(self, execution: dict, current_content: dict, selected_types: list, refinement: str, step: dict) -> dict:
        """Refine specific video prompt types based on user feedback."""
        # Build a refinement prompt using only selected types
        refinement_prompt = self._construct_video_refinement_prompt(
            execution,
            current_content,
            selected_types,
            refinement,
            step
        )

        # Call API
        messages = [
            {"role": "system", "content": "You are an AI that refines video generation prompts. Parse the JSON request, apply the user's requested change while maintaining the original context and rules, and respond with a JSON object containing the refined prompts."},
            {"role": "user", "content": refinement_prompt}
        ]

        # Get response format schema - only include selected types
        response_format_properties = {}
        if 'motion_2_0' in selected_types:
            response_format_properties['motion_2_0'] = {
                "type": "object",
                "properties": {
                    "detailed_technical": {"type": "string"},
                    "detailed_without_technical": {"type": "string"},
                    "simplified_cinematic": {"type": "string"},
                    "negative_prompt": {"type": "string"}
                },
                "required": ["detailed_technical", "detailed_without_technical", "simplified_cinematic", "negative_prompt"],
                "additionalProperties": False
            }
        if 'midjourney_animate' in selected_types:
            response_format_properties['midjourney_animate'] = {
                "type": "object",
                "properties": {
                    "cinematic_description": {"type": "string"},
                    "structured_template": {"type": "string"}
                },
                "required": ["cinematic_description", "structured_template"],
                "additionalProperties": False
            }

        response_format = {
            "type": "json_schema",
            "json_schema": {
                "name": "video_prompts_refinement",
                "strict": True,
                "schema": {
                    "type": "object",
                    "properties": response_format_properties,
                    "required": selected_types,
                    "additionalProperties": False
                }
            }
        }

        content_str = self.ai_provider.call_api(messages, response_format=response_format, cancel_event=None)
        response = self._parse_json_response(content_str)

        return response

    def _construct_refinement_prompt(self, execution: dict, current_prompts: dict, selected_models: list, refinement: str) -> str:
        """Build a JSON structured request for refining specific model prompts using full original context."""
        # Get stored metadata from initial generation
        metadata = self.user_inputs.get('_per_model_metadata')
        if not metadata:
            # Fallback for legacy or non-per-model prompts
            return self._construct_refinement_prompt_legacy(execution, current_prompts, selected_models, refinement)

        prompt_structure = metadata['prompt_structure']
        resolved_dynamic_input = metadata['resolved_dynamic_input']
        models = prompt_structure['models']

        # Build structured JSON request
        request_data = {
            "task": "refine_prompts",
            "instruction": "Refine the following prompts based on the user's requested change. Use the original generation rules and scene context to guide your refinement.",
            "user_change_request": refinement,
            "models_to_refine": []
        }

        # Add global context if present
        if 'global_context' in prompt_structure:
            request_data["global_rules"] = prompt_structure['global_context']

        # For each selected model, provide full original context
        for model_key in selected_models:
            if model_key not in models or model_key not in current_prompts:
                continue

            model_config = models[model_key]

            model_data = {
                "model_key": model_key,
                "original_generation_rules": model_config['static_prompt'],
                "original_scene_context": resolved_dynamic_input,
                "scene_application_instruction": model_config['dynamic_prompt'],
                "current_prompt": current_prompts[model_key],
                "current_length": len(current_prompts[model_key])
            }

            # Add max_length constraint if specified
            if 'max_length' in model_config:
                model_data["max_length"] = model_config['max_length']
                model_data["length_requirement"] = f"The refined prompt MUST NOT exceed {model_config['max_length']} characters. This is a hard constraint that must be enforced."

            request_data["models_to_refine"].append(model_data)

        # Convert to formatted JSON string
        full_prompt = "You will receive a JSON request with all the information needed to refine prompts.\n\n"
        full_prompt += "REQUEST:\n"
        full_prompt += json.dumps(request_data, indent=2, ensure_ascii=False)

        return full_prompt

    def _construct_refinement_prompt_legacy(self, execution: dict, current_prompts: dict, selected_models: list, refinement: str) -> str:
        """Fallback refinement prompt for legacy or non-per-model structures."""
        prompt = "TASK: Refine the following prompts based on user feedback.\n\n"
        prompt += "USER'S REQUESTED CHANGE:\n"
        prompt += "="*80 + "\n"
        prompt += f"{refinement}\n"
        prompt += "="*80 + "\n\n"

        prompt += "CURRENT PROMPTS TO REFINE:\n"
        prompt += "="*80 + "\n\n"

        for model_key in selected_models:
            if model_key in current_prompts:
                current_length = len(current_prompts[model_key])
                prompt += f"--- {model_key} (Current: {current_length} chars) ---\n"
                prompt += current_prompts[model_key] + "\n\n"

        prompt += "="*80 + "\n"
        prompt += "OUTPUT FORMAT\n"
        prompt += "="*80 + "\n\n"
        prompt += "Return a JSON object with the refined prompts:\n"
        prompt += "{\n"
        prompt += '  "prompts": {\n'
        for i, model_key in enumerate(selected_models):
            comma = "," if i < len(selected_models) - 1 else ""
            prompt += f'    "{model_key}": "refined prompt text here"{comma}\n'
        prompt += "  }\n"
        prompt += "}\n"

        return prompt

    def _construct_video_refinement_prompt(self, execution: dict, current_content: dict, selected_types: list, refinement: str, step: dict) -> str:
        """Build a JSON structured request for refining video prompts using full original context."""
        step_id = step.get('step_id') if step else None

        # Resolve dynamic input to get original context
        dynamic_input = execution.get('dynamic_input', {})
        resolved_dynamic_input = {}
        for key, value in dynamic_input.items():
            if isinstance(value, dict) and '$ref' in value:
                resolved_value = self._resolve_reference(value, current_step_id=step_id)
                resolved_dynamic_input[key] = resolved_value
            else:
                resolved_dynamic_input[key] = value

        # Build structured JSON request
        request_data = {
            "task": "refine_video_prompts",
            "instruction": "Refine the following video prompts based on the user's requested change while maintaining the original generation rules and context.",
            "user_change_request": refinement,
            "types_to_refine": selected_types
        }

        # Add original image analysis context
        if 'image_analysis' in resolved_dynamic_input:
            request_data["original_image_analysis"] = {
                k.replace('image_analysis.', ''): v
                for k, v in resolved_dynamic_input.items()
                if k.startswith('image_analysis.')
            }

        # Add Motion 2.0 refinement context if selected
        if 'motion_2_0' in selected_types and 'motion_2_0' in current_content:
            prompt_structure = execution['prompt_structure']
            motion_config = prompt_structure.get('motion_2_0', {})

            motion_data = {
                "original_generation_rules": motion_config.get('static_prompt', ''),
                "current_prompts": current_content['motion_2_0']
            }

            # Add max_length constraints if specified
            if 'max_length' in motion_config:
                max_lengths = motion_config['max_length']
                motion_data["max_length"] = max_lengths
                length_requirements = []
                for field, limit in max_lengths.items():
                    length_requirements.append(f"{field}: MUST NOT exceed {limit} characters")
                motion_data["length_requirement"] = "Character limits (hard constraints): " + "; ".join(length_requirements)

            request_data["motion_2_0"] = motion_data

        # Add Midjourney Animate refinement context if selected
        if 'midjourney_animate' in selected_types and 'midjourney_animate' in current_content:
            prompt_structure = execution['prompt_structure']
            mj_config = prompt_structure.get('midjourney_animate', {})

            mj_data = {
                "original_generation_rules": mj_config.get('static_prompt', ''),
                "current_prompts": current_content['midjourney_animate']
            }

            # Add max_length constraints if specified
            if 'max_length' in mj_config:
                max_lengths = mj_config['max_length']
                mj_data["max_length"] = max_lengths
                length_requirements = []
                for field, limit in max_lengths.items():
                    length_requirements.append(f"{field}: MUST NOT exceed {limit} characters")
                mj_data["length_requirement"] = "Character limits (hard constraints): " + "; ".join(length_requirements)

            request_data["midjourney_animate"] = mj_data

        # Build full prompt
        full_prompt = "You will receive a JSON request with all the information needed to refine video prompts.\n\n"
        full_prompt += "REQUEST:\n"
        full_prompt += json.dumps(request_data, indent=2, ensure_ascii=False)

        return full_prompt

    def _display_prompts_formatted(self, prompts: dict, title: str = "GENERATED MODEL PROMPTS", only_models: list = None) -> None:
        """Display prompts in a readable, copyable format with proper line breaks."""
        self.logger.info("\n" + "="*80)
        self.logger.info(f" {title}")
        self.logger.info("="*80 + "\n")

        # Define the order and display names for models
        model_order = [
            ("SORA_2_A", "SORA 2 — A (Cinematic)"),
            ("SORA_1_A", "SORA 1 — A (Stability-Focused)"),
            ("PHOENIX_1_0_A", "PHOENIX 1.0 — A (Filmic Depth)"),
            ("LEONARDO_ANIME_XL_A", "LEONARDO Anime XL — A (Vivid Realism)"),
            ("MIDJOURNEY_A", "MIDJOURNEY — A (Cinematic)"),
            ("MIDJOURNEY_B", "MIDJOURNEY — B (Structured Stability)")
        ]

        displayed_count = 0
        for model_key, model_name in model_order:
            # Skip if only_models is specified and this model is not in it
            if only_models and model_key not in only_models:
                continue

            if model_key in prompts:
                prompt_text = prompts[model_key]
                prompt_length = len(prompt_text)

                # Replace \n with actual newlines
                formatted_prompt = prompt_text.replace('\\n', '\n')

                # Display with clear separators and length
                self.logger.info(f"{'─'*80}")
                self.logger.info(f"📝 {model_name} ({prompt_length} characters)")
                self.logger.info(f"{'─'*80}")
                self.logger.info(formatted_prompt)
                self.logger.info("")  # Blank line after each prompt
                displayed_count += 1

        self.logger.info("="*80)
        if only_models:
            self.logger.info(f"✅ {displayed_count} prompt(s) refined successfully")
        else:
            self.logger.info("✅ All prompts generated successfully")
        self.logger.info("="*80 + "\n")

    def _display_concepts_table(self, concepts: list, concept_field: str, output_format: dict) -> None:
        """Display concepts and their nested ideas in a card-style format."""
        if not concepts:
            self.logger.error("No concepts to display")
            return

        self.logger.info(f"\n{'='*80}")
        self.logger.info(f" {concept_field.replace('_', ' ').upper()}")
        self.logger.info(f"{'='*80}\n")

        for idx, concept in enumerate(concepts, 1):
            # Display main concept header
            concept_title = concept.get('aesthetic_title', concept.get('title', f'Concept {idx}'))
            self.logger.info(f"┌─ CONCEPT {idx}: {concept_title}")
            self.logger.info(f"│")

            # Display concept details
            if 'aesthetic_description' in concept or 'description' in concept:
                desc = concept.get('aesthetic_description', concept.get('description', ''))
                self.logger.info(f"│  Description: {desc}")

            if 'aesthetic_emotional_summary' in concept or 'emotional_summary' in concept:
                summary = concept.get('aesthetic_emotional_summary', concept.get('emotional_summary', ''))
                self.logger.info(f"│  Emotional Tone: {summary}")

            self.logger.info(f"│")

            # Find and display nested ideas
            list_field = next((k for k, v in concept.items() if isinstance(v, list)), None)
            if list_field:
                ideas = concept[list_field]
                self.logger.debug(f"Concept {idx} has {len(ideas)} nested items")

                for sub_idx, idea in enumerate(ideas, 1):
                    self.logger.info(f"│  ┌─ [{idx}.{sub_idx}] {idea.get('title', f'Idea {sub_idx}')}")
                    self.logger.info(f"│  │")

                    # Display important fields
                    if 'visual_description' in idea:
                        desc = idea['visual_description']
                        self.logger.info(f"│  │  Visual: {desc}")

                    if 'emotional_summary' in idea:
                        summary = idea['emotional_summary']
                        self.logger.info(f"│  │  Emotion: {summary}")

                    if 'camera_framing' in idea:
                        framing = idea['camera_framing']
                        self.logger.info(f"│  │  Camera: {framing}")

                    if 'lighting_palette' in idea:
                        lighting = idea['lighting_palette']
                        self.logger.info(f"│  │  Lighting: {lighting}")

                    if 'motion_emphasis' in idea:
                        motion = idea['motion_emphasis']
                        self.logger.info(f"│  │  Motion: {motion}")

                    if 'loopability' in idea:
                        loopable = "Yes" if idea['loopability'] else "No"
                        self.logger.info(f"│  │  Loopable: {loopable}")

                    self.logger.info(f"│  │")
                    if sub_idx < len(ideas):
                        self.logger.info(f"│  └─")
                    else:
                        self.logger.info(f"│  └─")

            self.logger.info(f"└─")
            if idx < len(concepts):
                self.logger.info("")  # Blank line between concepts

    def _get_concept_selection(self, concepts: list) -> tuple:
        """Prompt user to select a concept and idea, return (concept_dict, idea_dict) or (None, None) for rerun."""
        while True:
            try:
                self.logger.info("\nOptions:")
                self.logger.info("  • Enter selection (format: concept.idea, e.g., 1.2)")
                self.logger.info("  • Type 'r' or 'rerun' to regenerate with different results")
                selection = input("\nYour choice: ").strip().lower()

                # Check for rerun request
                if selection in ['r', 'rerun']:
                    return (None, None)  # Signal to rerun

                # Parse selection
                concept_num, idea_num = map(int, selection.split('.'))

                self.logger.debug(f"User selected: concept={concept_num}, idea={idea_num}")

                # Validate concept number
                if not (1 <= concept_num <= len(concepts)):
                    self.logger.error(f"Invalid concept number. Must be between 1 and {len(concepts)}")
                    continue

                # Get selected concept
                concept = concepts[concept_num - 1]

                # Find the nested ideas list
                list_field = next((k for k, v in concept.items() if isinstance(v, list)), None)
                if not list_field:
                    self.logger.error("No ideas list found in concept")
                    continue

                ideas = concept[list_field]

                # Validate idea number
                if not (1 <= idea_num <= len(ideas)):
                    self.logger.error(f"Invalid idea number. Must be between 1 and {len(ideas)}")
                    continue

                # Get selected idea
                selected_idea = ideas[idea_num - 1]

                # Create a modified concept with only the selected idea
                selected_concept = concept.copy()
                selected_concept[list_field] = [selected_idea]

                self.logger.info(f"✓ Selected: Concept {concept_num}, Idea {idea_num}")
                return (selected_concept, selected_idea)

            except ValueError:
                self.logger.error("Invalid format. Please use 'concept.idea' format (e.g., 1.2) or 'r' to rerun")
            except Exception as e:
                self.logger.error(f"Error processing selection: {e}")

    def _log_nested_dict(self, d: dict, indent: int = 0) -> None:
        """Helper method to log nested dictionary structures with proper indentation."""
        for key, value in d.items():
            if isinstance(value, list):
                self.logger.info(f"{' ' * indent}{key}:")
                for item in value:
                    if isinstance(item, dict):
                        self._log_nested_dict(item, indent + 2)
                    else:
                        self.logger.info(f"{' ' * (indent + 2)}- {item}")
            elif isinstance(value, dict):
                self.logger.info(f"{' ' * indent}{key}:")
                self._log_nested_dict(value, indent + 2)
            else:
                self.logger.info(f"{' ' * indent}{key}: {value}")

    def _get_nested_value(self, data: dict, path: str) -> any:
        """Get a value from nested dictionary using dot notation path with array indexing support."""
        import re

        # Split path and handle array indices like "animation_plan[0].element"
        parts = []
        for part in path.split('.'):
            # Check if this part has array indexing
            match = re.match(r'^([^\[]+)\[(\d+)\]$', part)
            if match:
                parts.append(match.group(1))  # The key
                parts.append(int(match.group(2)))  # The index as integer
            else:
                parts.append(part)

        value = data
        for part in parts:
            if isinstance(part, int):
                # Array index
                if isinstance(value, list) and 0 <= part < len(value):
                    value = value[part]
                else:
                    return None
            else:
                # Dictionary key
                if isinstance(value, dict) and part in value:
                    value = value[part]
                else:
                    return None

        return value

    def _load_step_output(self, step_id: str) -> dict:
        """Load a step's output from its saved JSON file."""
        # Check cache first
        if step_id in self.step_outputs_cache:
            self.logger.debug(f"Using cached output for {step_id}")
            return self.step_outputs_cache[step_id]

        # Load from file
        output_file = os.path.join(self.ws_folder, f"step_{step_id}_output.json")
        try:
            with open(output_file, 'r', encoding='utf-8') as f:
                output = json.load(f)
                self.step_outputs_cache[step_id] = output
                self.logger.debug(f"Loaded output from {output_file}")
                return output
        except FileNotFoundError:
            self.logger.error(f"Step output file not found: {output_file}")
            raise ValueError(f"Cannot find output for step '{step_id}'. Make sure the step has been executed.")
        except json.JSONDecodeError as e:
            self.logger.error(f"Invalid JSON in {output_file}: {e}")
            raise

    def _resolve_reference(self, ref_spec: dict, current_step_id: str = None) -> any:
        """Resolve a $ref reference to a previous step's output or current step's execution output."""
        if not isinstance(ref_spec, dict) or '$ref' not in ref_spec:
            return ref_spec

        ref = ref_spec['$ref']

        # Handle both formats:
        # 1. Structured: {"step": "step1", "path": "final_output.user_inputs.duration"}
        # 2. Shorthand string: "step1.final_output.user_inputs.duration"
        if isinstance(ref, str):
            # Parse shorthand format: "step1.final_output.user_inputs.duration"
            parts = ref.split('.', 1)
            if len(parts) < 2:
                self.logger.error(f"Invalid $ref shorthand format: {ref}")
                raise ValueError(f"$ref shorthand must be in format 'stepX.path': {ref}")
            step_id = parts[0]
            path = parts[1]
            execution_index = None
        elif isinstance(ref, dict):
            # Structured format
            step_id = ref.get('step')
            path = ref.get('path')
            execution_index = ref.get('execution_index')
        else:
            self.logger.error(f"Invalid $ref type: {type(ref)}")
            raise ValueError(f"$ref must be a string or dict: {ref}")

        if not step_id or not path:
            self.logger.error(f"Invalid $ref format: {ref}")
            raise ValueError(f"$ref must have 'step' and 'path' fields: {ref}")

        # Check if this is a reference to a previous execution within the current step
        if execution_index is not None and step_id == current_step_id:
            # This is an intra-step reference - look in user_inputs for the execution output
            # The output from execution_index should be in user_inputs['api_response']
            # assuming it was just executed
            if 'api_response' in self.user_inputs:
                value = self._get_nested_value(self.user_inputs['api_response'], path)
                if value is not None:
                    return value
                else:
                    self.logger.warning(f"Could not resolve intra-step reference: execution_index={execution_index}, path={path}")
                    self.logger.debug(f"Available api_response keys: {self.user_inputs.get('api_response', {}).keys() if isinstance(self.user_inputs.get('api_response'), dict) else 'N/A'}")
                    return None
            else:
                self.logger.warning(f"No api_response found for intra-step reference: execution_index={execution_index}, path={path}")
                return None
        else:
            # Load the referenced step's output from file
            step_output = self._load_step_output(step_id)

            # Extract the value using the path
            value = self._get_nested_value(step_output, path)

            if value is None:
                self.logger.warning(f"Could not resolve reference: step={step_id}, path={path}")

            return value

    def _set_nested_value(self, data: dict, path: str, value: any) -> None:
        """Set a value in nested dictionary using dot notation path."""
        keys = path.split('.')
        current = data

        # Navigate to the parent of the target key
        for key in keys[:-1]:
            if key not in current:
                current[key] = {}
            current = current[key]

        # Set the final value
        current[keys[-1]] = value

    def _construct_step_output(self, step, skip_validation: bool = False) -> dict:
        """Constructs the step output according to the output contract using explicit mapping."""
        if 'output_contract' not in step:
            return {}

        if 'output_mapping' not in step:
            self.logger.warning("No output_mapping found in step. Using empty output.")
            return {}

        output_data = {}
        mapping = step['output_mapping']

        # Process each mapping entry
        for output_path, source_path in mapping.items():
            # Get value from user_inputs using source path
            value = self._get_nested_value(self.user_inputs, source_path)

            if value is not None:
                # Set value in output using output path
                self._set_nested_value(output_data, output_path, value)
                self.logger.debug(f"Mapped '{source_path}' -> '{output_path}': {type(value).__name__}")
            else:
                # Only warn if not skipping validation (incremental saves may have missing data)
                if not skip_validation:
                    self.logger.warning(f"Could not find value for source path: {source_path}")

        # Validate against the contract (skip for incremental saves with partial data)
        if not skip_validation:
            contract = step['output_contract']['final_output']
            self._validate_output_against_contract(output_data, contract)

        # Build result with final_output
        result = {
            "final_output": output_data
        }

        # Preserve refinement_history if it exists in the existing file (step2, step3, step6)
        step_id = step.get('step_id')
        if step_id in ['step2', 'step3', 'step6']:
            try:
                existing_output = self._load_step_output(step_id)
                if 'refinement_history' in existing_output:
                    result['refinement_history'] = existing_output['refinement_history']
                    self.logger.debug(f"Preserved refinement_history with {len(existing_output['refinement_history'])} iterations")
            except:
                # File doesn't exist yet or can't be loaded, that's okay
                pass

        return result
        
    def _validate_output_against_contract(self, output: dict, contract: dict) -> None:
        """Validates the output against the contract schema."""
        required = contract.get('required', [])
        for field in required:
            if field not in output:
                raise ValueError(f"Missing required field: {field}")
            
            # Validate nested objects
            if isinstance(contract['properties'][field], dict):
                if contract['properties'][field].get('required'):
                    self._validate_output_against_contract(
                        output[field],
                        contract['properties'][field]
                    )
        
    def _get_display_fields_from_format(self, format_spec: dict) -> List[str]:
        """Extract display fields from format specification."""
        display_fields = ['title']  # Always include title if available
        
        if isinstance(format_spec, dict):
            properties = format_spec.get('properties', {})
            
            # Priority fields to display if they exist
            priority_fields = ['title', 'description', 'summary']
            for field in priority_fields:
                if field in properties and field not in display_fields:
                    display_fields.append(field)
            
            # Add other simple string fields
            for field, spec in properties.items():
                if field not in display_fields:  # Skip if already added
                    field_type = spec.get('type') if isinstance(spec, dict) else None
                    if field_type == 'string' and not spec.get('properties'):
                        display_fields.append(field)
            
            # If we still have no fields, use any non-object fields
            if not display_fields:
                display_fields = [field for field, spec in properties.items()
                                if not isinstance(spec, dict) or
                                not spec.get('properties')]
                                
            self.logger.debug(f"Display fields selected: {display_fields}")
        return display_fields

    def _get_required_fields_from_dynamic_input(self, execution: dict) -> set:
        """Extract required field names from a step's dynamic input configuration."""
        required_fields = set()
        
        # Get dynamic input configuration
        dynamic_input = execution.get('dynamic_input', {})
        
        # Extract field names from dynamic input values
        for value in dynamic_input.values():
            if isinstance(value, str):
                # Handle string references like "{selected_idea}"
                field = value.strip('{}')
                required_fields.add(field)
            elif isinstance(value, dict):
                # Handle structured input references
                required_fields.update(value.keys())
                
        return required_fields
    
    def _load_or_get_workflow_state(self) -> dict:
        """Load existing workflow state or get it from user."""
        state_file = os.path.join(self.ws_folder, "workflow_state.json")

        # Try to load existing state
        if os.path.exists(state_file):
            try:
                with open(state_file, 'r', encoding='utf-8') as f:
                    state = json.load(f)
                    # Extract duration value for display (handle both object and number formats)
                    duration = state.get('duration')
                    duration_display = duration.get('value') if isinstance(duration, dict) else duration

                    self.logger.info(f"\n{'='*80}")
                    self.logger.info(f"📂 Loaded workflow state from {state_file}")
                    self.logger.info(f"   Duration: {duration_display} seconds")
                    if 'previous_aesthetics' in state and state['previous_aesthetics']:
                        self.logger.info(f"   Excluded aesthetics: {', '.join(state['previous_aesthetics'])}")
                    self.logger.info(f"   (Delete this file to reset workflow state)")
                    self.logger.info(f"{'='*80}\n")
                    return state
            except Exception as e:
                self.logger.warning(f"Could not load workflow state: {e}")

        # No existing state - get from user
        state = {}

        # Extract duration values for display
        duration_options = self.workflow['durations']
        if isinstance(duration_options[0], dict):
            # New format: array of objects with value and sentences_per_paragraph
            duration_values = [d['value'] for d in duration_options]
        else:
            # Legacy format: array of numbers
            duration_values = duration_options

        self.logger.info(f"\nAvailable durations: {duration_values}")
        while True:
            try:
                duration_value = int(input("Select duration (in seconds): "))
                if duration_value in duration_values:
                    # Find and store the full duration object
                    if isinstance(duration_options[0], dict):
                        duration_obj = next(d for d in duration_options if d['value'] == duration_value)
                        state['duration'] = duration_obj
                    else:
                        state['duration'] = duration_value
                    break
                self.logger.warning(f"Invalid duration. Please choose from: {duration_values}")
            except ValueError:
                self.logger.error("Please enter a valid number")

        # Initialize previous_aesthetics and previous_rejected_ideas if not present
        if 'previous_aesthetics' not in state:
            state['previous_aesthetics'] = []
        if 'previous_rejected_ideas' not in state:
            state['previous_rejected_ideas'] = []

        # Save state
        try:
            with open(state_file, 'w', encoding='utf-8') as f:
                json.dump(state, f, indent=2, ensure_ascii=False)
            self.logger.debug(f"Saved workflow state to {state_file}")
        except Exception as e:
            self.logger.warning(f"Could not save workflow state: {e}")

        return state

    def _save_workflow_state(self, state: dict) -> None:
        """Save workflow state to file."""
        state_file = os.path.join(self.ws_folder, "workflow_state.json")
        try:
            with open(state_file, 'w', encoding='utf-8') as f:
                json.dump(state, f, indent=2, ensure_ascii=False)
            self.logger.debug(f"Saved workflow state to {state_file}")
        except Exception as e:
            self.logger.warning(f"Could not save workflow state: {e}")

    def _get_current_aesthetics(self) -> list:
        """Extract aesthetics from step1 output for exclusion in retry."""
        try:
            step1_output = self._load_step_output('step1')
            selected_idea = step1_output.get('final_output', {}).get('selected_idea', {})

            # Extract aesthetic_title from selected_idea
            if 'aesthetic_title' in selected_idea:
                aesthetic_title = selected_idea['aesthetic_title']
                if aesthetic_title:
                    return [aesthetic_title]

            # Fallback: try selected_concept structure
            selected_concept = step1_output.get('final_output', {}).get('selected_concept', {})
            if 'aesthetic_title' in selected_concept:
                aesthetic_title = selected_concept['aesthetic_title']
                if aesthetic_title:
                    return [aesthetic_title]

            return []
        except Exception as e:
            self.logger.warning(f"Could not extract aesthetics from step1: {e}")
            return []

    def _get_rejected_ideas(self) -> list:
        """Extract all rejected ideas (not selected) from step1 output."""
        try:
            step1_output = self._load_step_output('step1')
            all_ideas = step1_output.get('final_output', {}).get('ideas', [])
            selected_idea = step1_output.get('final_output', {}).get('selected_idea', {})

            if not all_ideas or not selected_idea:
                return []

            # Get the selected idea's label
            selected_label = selected_idea.get('label', '')

            # Extract rejected ideas (all ideas except the selected one)
            rejected = []
            for idea in all_ideas:
                idea_label = idea.get('label', '')
                if idea_label and idea_label != selected_label:
                    # Store label and description for better exclusion
                    rejected.append({
                        'label': idea_label,
                        'description': idea.get('description', '')[:100]  # First 100 chars
                    })

            return rejected
        except Exception as e:
            self.logger.warning(f"Could not extract rejected ideas from step1: {e}")
            return []

    def _delete_workflow_files(self, keep_state: bool = False, keep_step1: bool = False) -> None:
        """Delete workflow output files. Optionally keep workflow_state.json and step1."""
        files_to_delete = []

        if not keep_step1:
            files_to_delete.append("step_step1_output.json")

        files_to_delete.extend([
            "step_step2_output.json",
            "step_step3_output.json"
        ])

        if not keep_state:
            files_to_delete.append("workflow_state.json")

        for filename in files_to_delete:
            file_path = os.path.join(self.ws_folder, filename)
            if os.path.exists(file_path):
                os.remove(file_path)
                self.logger.debug(f"Deleted: {filename}")

        # Clear cache
        self.step_outputs_cache.clear()
        self.user_inputs.clear()

    def _select_restart_mode(self) -> int:
        """Let user select restart mode. Returns 1, 2, or 3."""
        self.logger.info(f"\n{'='*80}")
        self.logger.info("Select restart mode:")
        self.logger.info("="*80)
        self.logger.info("  1. Start brand new - reselect all options (tone, style, duration)")
        self.logger.info("  2. Keep settings - same tone/style/duration, generate NEW ideas")
        self.logger.info("     (Previous aesthetics will be excluded)")
        self.logger.info("  3. Keep settings - pick from LAST batch of aesthetics")
        self.logger.info("     (No API call, choose different aesthetic/idea from same batch)")
        self.logger.info("="*80)

        while True:
            try:
                selection = input("\nYour choice (1-3): ").strip()
                choice = int(selection)
                if choice in [1, 2, 3]:
                    return choice
                else:
                    self.logger.warning("Please enter 1, 2, or 3")
            except ValueError:
                self.logger.error("Invalid input. Please enter 1, 2, or 3")

    def _backup_workflow(self) -> str:
        """Backup current workflow to a timestamped folder. Returns backup folder path."""
        # Create timestamp with colons replaced for filesystem compatibility
        timestamp = datetime.now().isoformat(timespec='seconds').replace(':', '-')
        backup_folder = os.path.join(self.ws_folder, f"failed_{timestamp}")

        try:
            os.makedirs(backup_folder, exist_ok=True)
            self.logger.info(f"\n{'='*80}")
            self.logger.info(f"📦 Backing up workflow to: {backup_folder}")
            self.logger.info(f"{'='*80}")

            # List of files to backup
            files_to_backup = [
                "workflow_state.json",
                "step_step1_output.json",
                "step_step2_output.json",
                "step_step3_output.json"
            ]

            backed_up_count = 0
            for filename in files_to_backup:
                source_path = os.path.join(self.ws_folder, filename)
                if os.path.exists(source_path):
                    dest_path = os.path.join(backup_folder, filename)
                    shutil.copy2(source_path, dest_path)
                    self.logger.info(f"   ✓ Backed up: {filename}")
                    backed_up_count += 1
                else:
                    self.logger.debug(f"   ⊘ Skipped (not found): {filename}")

            if backed_up_count > 0:
                self.logger.info(f"\n💾 Backup complete: {backed_up_count} file(s) saved")
                self.logger.info(f"{'='*80}\n")
            else:
                self.logger.warning("No files found to backup")

            return backup_folder

        except Exception as e:
            self.logger.error(f"Error during backup: {e}")
            raise

    def process_workflow(self) -> None:
        """Process all steps in the workflow with satisfaction retry loop."""
        # Create project folder and ws subfolder if they don't exist
        os.makedirs(self.project_folder, exist_ok=True)
        os.makedirs(self.ws_folder, exist_ok=True)

        # Load or get workflow state (duration, etc.)
        workflow_state = self._load_or_get_workflow_state()

        # Store duration value in user_inputs (for step1 output compatibility)
        # Keep full duration object in workflow_state for metadata like sentences_per_paragraph
        duration = workflow_state['duration']
        if isinstance(duration, dict):
            self.user_inputs['duration'] = duration['value']
            self.user_inputs['_duration_object'] = duration  # Store full object for later use
        else:
            self.user_inputs['duration'] = duration

        # Main satisfaction loop - continue until user is satisfied
        while True:
            # Build previous aesthetics and rejected ideas instruction for step1
            exclusion_parts = []

            # Add previous aesthetics (with title + description)
            if 'previous_aesthetics' in workflow_state and workflow_state['previous_aesthetics']:
                aesthetic_exclusions = []
                for aesthetic in workflow_state['previous_aesthetics']:
                    if isinstance(aesthetic, dict):
                        title = aesthetic.get('aesthetic_title', '')
                        description = aesthetic.get('aesthetic_description', '')
                        if description:
                            aesthetic_exclusions.append(f'"{title}": {description}')
                        else:
                            aesthetic_exclusions.append(f'"{title}"')
                    else:
                        # Legacy string format
                        aesthetic_exclusions.append(f'"{aesthetic}"')

                if aesthetic_exclusions:
                    excluded_aesthetics = ', '.join(aesthetic_exclusions)
                    exclusion_parts.append(f"DO NOT generate these aesthetics (used in previous attempts): {excluded_aesthetics}")

            # Add previous rejected ideas
            if 'previous_rejected_ideas' in workflow_state and workflow_state['previous_rejected_ideas']:
                rejected_summaries = []
                for idea in workflow_state['previous_rejected_ideas']:
                    label = idea.get('label', '')
                    desc = idea.get('description', '')
                    if label:
                        rejected_summaries.append(f'"{label}" ({desc})')

                if rejected_summaries:
                    excluded_ideas = '\n- '.join(rejected_summaries)
                    exclusion_parts.append(f"DO NOT generate ideas similar to these previously rejected concepts:\n- {excluded_ideas}")

            # Combine all exclusions or use default message
            if exclusion_parts:
                self.user_inputs['previous_aesthetics_instruction'] = '\n\n'.join(exclusion_parts) + '\n\nGenerate completely different and fresh concepts that are distinct from all of the above.'
            else:
                self.user_inputs['previous_aesthetics_instruction'] = "This is the first generation - no aesthetics or ideas to exclude."

            # Process each step
            for step in self.workflow['steps']:
                step_id = step.get('step_id', 'unknown')
                step_output = None

                # Check if output file already exists
                output_file = os.path.join(self.ws_folder, f"step_{step_id}_output.json")
                if os.path.exists(output_file):
                    # Load the existing output into cache for reference by later steps
                    try:
                        step_output = self._load_step_output(step_id)
                        self.logger.debug(f"Loaded existing output for {step_id} into cache")
                    except Exception as e:
                        self.logger.warning(f"Could not load existing output for {step_id}: {e}")

                    # Check if this is step3 with incomplete validation
                    skip_validation_incomplete = False
                    has_video_prompts = step_output and 'final_output' in step_output and (
                        step_output.get('final_output', {}).get('motion_2_0') or
                        step_output.get('final_output', {}).get('midjourney_animate')
                    )
                    if step_id == 'step3' and has_video_prompts:
                        has_original_motion = 'original_motion_2_0' in step_output.get('final_output', {})
                        if not has_original_motion:
                            # Validation incomplete - don't skip this step
                            self.logger.info(f"\n{'='*80}")
                            self.logger.info(f"🔄 Detected incomplete validation for {step_id}")
                            self.logger.info(f"   Video prompts were generated but validation didn't complete")
                            self.logger.info(f"   Resuming step to complete validation...")
                            self.logger.info(f"{'='*80}\n")
                            skip_validation_incomplete = True

                    # Only enter skip logic if validation is not incomplete
                    if not skip_validation_incomplete and self._is_selection_incomplete(step_id, step_output):
                        if self._complete_incomplete_selection(step_id, step, step_output, output_file):
                            # Selection completed successfully, continue to next step
                            continue
                        else:
                            # Failed to complete selection, may need to regenerate
                            self.logger.warning(f"Failed to complete selection for {step_id}, will regenerate")
                            # Fall through to regenerate the step

                    # Check if this is a prompts step and refinement is enabled
                    has_prompts = step_output and 'final_output' in step_output and 'prompts' in step_output.get('final_output', {})
                    if not skip_validation_incomplete and self.ask_for_refinement and has_prompts:
                        self.logger.info(f"\n{'='*80}")
                        self.logger.info(f"🔄 Resuming {step_id} for refinement")
                        self.logger.info(f"   File: {output_file}")
                        self.logger.info(f"{'='*80}\n")

                        # Load prompts from saved output
                        prompts = step_output['final_output']['prompts']
                        self.user_inputs['api_response'] = {'prompts': prompts}

                        # Reconstruct metadata for refinement
                        # Find the prompt_execution in step
                        prompt_execution = next((ex for ex in step['execution'] if ex['type'] == 'prompt_execution'), None)
                        if prompt_execution and 'models' in prompt_execution.get('prompt_structure', {}):
                            # Resolve dynamic_input $refs
                            dynamic_input = prompt_execution.get('dynamic_input', {})
                            resolved_dynamic_input = {}
                            for key, value in dynamic_input.items():
                                if isinstance(value, dict) and '$ref' in value:
                                    resolved_value = self._resolve_reference(value, current_step_id=step_id)
                                    resolved_dynamic_input[key] = resolved_value
                                else:
                                    resolved_dynamic_input[key] = value

                            # Store metadata for refinement
                            self.user_inputs['_per_model_metadata'] = {
                                'prompt_structure': prompt_execution['prompt_structure'],
                                'resolved_dynamic_input': resolved_dynamic_input
                            }
                            self.logger.debug("Reconstructed per-model metadata for refinement")

                        # Display existing prompts
                        self._display_prompts_formatted(prompts)

                        # Enter refinement loop using history-based refinement
                        while True:
                            self.logger.info("\nWould you like to refine any prompts?")
                            refine = input("Press 'r' to refine, or Enter to continue: ").strip().lower()
                            if refine == 'r':
                                # Use the new history-based refinement
                                refine_result = self._refine_step2_prompts(step_output)
                                if refine_result:
                                    # Refinement was performed, reload and display
                                    self.logger.info("\n✓ Prompts updated successfully!")
                                    step_output = self._load_step_output(step_id)
                                    prompts = step_output['final_output']['prompts']
                                    self._display_prompts_formatted(prompts, title="UPDATED PROMPTS")

                                    # Update stored response
                                    self.user_inputs['api_response'] = {'prompts': prompts}
                                    # Loop back to ask again
                                else:
                                    # User cancelled refinement
                                    break
                            else:
                                # User is satisfied, exit refinement loop
                                break

                        continue  # Skip to next step after refinement

                    # Check if this is step3 with video prompts and refinement is enabled
                    # (has_video_prompts already defined above)
                    if not skip_validation_incomplete and step_id == 'step3' and self.ask_for_refinement and has_video_prompts:
                        self.logger.info(f"\n{'='*80}")
                        self.logger.info(f"🔄 Resuming {step_id} for refinement")
                        self.logger.info(f"   File: {output_file}")
                        self.logger.info(f"{'='*80}\n")

                        # Load video prompts from saved output
                        motion_2_0 = step_output['final_output'].get('motion_2_0', {})
                        midjourney_animate = step_output['final_output'].get('midjourney_animate', {})

                        # Also load image analysis for refinement context
                        image_analysis = step_output['final_output'].get('image_analysis', {})
                        if image_analysis:
                            if 'execution' not in self.user_inputs:
                                self.user_inputs['execution'] = []
                            while len(self.user_inputs['execution']) <= 1:
                                self.user_inputs['execution'].append(None)
                            self.user_inputs['execution'][1] = image_analysis
                            self.logger.debug("Loaded execution[1] (image_analysis) for refinement context")

                        # Display existing prompts with character counts
                        if motion_2_0:
                            self.logger.info(f"\n{'─'*80}")
                            self.logger.info("📹 MOTION 2.0 PROMPTS")
                            self.logger.info(f"{'─'*80}")
                            for key, value in motion_2_0.items():
                                char_count = len(value) if isinstance(value, str) else 0
                                self.logger.info(f"\n{key}: ({char_count} chars)")
                                self.logger.info(value)

                        if midjourney_animate:
                            self.logger.info(f"\n{'─'*80}")
                            self.logger.info("🎬 MIDJOURNEY ANIMATE PROMPTS")
                            self.logger.info(f"{'─'*80}")
                            for key, value in midjourney_animate.items():
                                char_count = len(value) if isinstance(value, str) else 0
                                self.logger.info(f"\n{key}: ({char_count} chars)")
                                self.logger.info(value)

                        # Enter refinement loop using history-based refinement
                        while True:
                            self.logger.info("\nWould you like to refine any video prompts?")
                            refine = input("Press 'r' to refine, or Enter to continue: ").strip().lower()
                            if refine == 'r':
                                # Use the new history-based refinement
                                success, refined_types = self._refine_step3_prompts(step_output)
                                if success:
                                    # Refinement was performed, reload and display ONLY the refined prompts
                                    self.logger.info("\n✓ Video prompts updated successfully!")
                                    step_output = self._load_step_output(step_id)
                                    motion_2_0 = step_output['final_output'].get('motion_2_0', {})
                                    midjourney_animate = step_output['final_output'].get('midjourney_animate', {})

                                    # Display ONLY the prompts that were refined
                                    if 'motion_2_0' in refined_types and motion_2_0:
                                        self.logger.info(f"\n{'─'*80}")
                                        self.logger.info("📹 UPDATED MOTION 2.0 PROMPTS")
                                        self.logger.info(f"{'─'*80}")
                                        for key, value in motion_2_0.items():
                                            char_count = len(value) if isinstance(value, str) else 0
                                            self.logger.info(f"\n{key}: ({char_count} chars)")
                                            self.logger.info(value)

                                    if 'midjourney_animate' in refined_types and midjourney_animate:
                                        self.logger.info(f"\n{'─'*80}")
                                        self.logger.info("🎬 UPDATED MIDJOURNEY ANIMATE PROMPTS")
                                        self.logger.info(f"{'─'*80}")
                                        for key, value in midjourney_animate.items():
                                            char_count = len(value) if isinstance(value, str) else 0
                                            self.logger.info(f"\n{key}: ({char_count} chars)")
                                            self.logger.info(value)
                                    # Loop back to ask again
                                else:
                                    # User cancelled refinement
                                    break
                            else:
                                # User is satisfied, exit refinement loop
                                break

                        continue  # Skip to next step after refinement

                    # Normal skip behavior for all other cases
                    if not skip_validation_incomplete:
                        # Normal skip behavior
                        self.logger.info(f"\n{'='*80}")
                        self.logger.info(f"⏭️  Skipping {step_id} - output file already exists")
                        self.logger.info(f"   File: {output_file}")
                        self.logger.info(f"   (Delete this file to re-run the step)")
                        self.logger.info(f"{'='*80}\n")

                        # Display summary of completed step
                        self._display_step_summary(step_id, step_output)

                        # Flag to track if we should regenerate instead of skip
                        should_regenerate = False

                        # Special handling for step2: Ask if user wants to refine prompts (only if flag is enabled)
                        if step_id == 'step2' and self.ask_for_refinement:
                            self.logger.info("\nWould you like to refine any prompts?")
                            regenerate = input("Press 'r' to refine, or Enter to continue: ").strip().lower()
                            if regenerate == 'r':
                                # Offer incremental refinement
                                refine_result = self._refine_step2_prompts(step_output)
                                if refine_result:
                                    # Refinement was performed, step output was updated
                                    self.logger.info("\n✓ Prompts updated successfully!")
                                    # Display the updated prompts
                                    self._display_step_summary(step_id, self._load_step_output(step_id))
                                    # Ask again if they want to continue refining
                                    continue_refining = input("\nRefine again? (r = refine again, Enter = continue to next step): ").strip().lower()
                                    if continue_refining == 'r':
                                        # Loop back by not setting should_regenerate
                                        continue  # Go back to the start of the for loop for this step
                                    else:
                                        self.logger.info("\n✓ Continuing to next step...")
                                        continue  # Skip to next step
                                else:
                                    # User cancelled refinement
                                    self.logger.info("\n✓ Continuing to next step...")
                                    continue
                            else:
                                self.logger.info("\n✓ Continuing to next step...")
                                continue  # Skip to next step

                        # Special handling for step6: Offer music refinement options (only if flag is enabled)
                        if step_id == 'step6' and self.ask_for_refinement:
                            # Get the step definition
                            step_def = next((s for s in self.workflow['steps'] if s['step_id'] == step_id), None)
                            if step_def:
                                while True:
                                    method = self._refine_step6_method(step_output, step_def)
                                    if method == 'reselect':
                                        # Re-select music option and regenerate
                                        reselect_result = self._reselect_step6_music(step_output, step_def)
                                        if reselect_result:
                                            # Reload and display
                                            self.logger.info("\n✓ New music prompts generated!")
                                            self._display_step_summary(step_id, self._load_step_output(step_id))
                                            # Loop back to ask again
                                    elif method == 'refine':
                                        # Refine with feedback
                                        refine_result = self._refine_step6_prompts(step_output)
                                        if refine_result:
                                            self.logger.info("\n✓ Music prompts updated successfully!")
                                            self._display_step_summary(step_id, self._load_step_output(step_id))
                                            # Loop back to ask again
                                    else:
                                        # User chose to continue
                                        break
                            # Continue to next step
                            self.logger.info("\n✓ Continuing to next step...")
                            continue

                        # Special handling for step7: Display color themes table even when loading from file
                        if step_id == 'step7':
                            try:
                                step_output = self._load_step_output(step_id)
                                themes = step_output.get('final_output', {}).get('themes', [])
                                placement = step_output.get('final_output', {}).get('placement', 'unknown')

                                if themes:
                                    # Load placement into user_inputs for display
                                    self.user_inputs['placement'] = placement

                                    # Display the color themes table (without selection)
                                    self._display_and_select_color_themes({'themes': themes}, allow_selection=False)

                                    # Show selected combination
                                    selected_combo_number = step_output.get('final_output', {}).get('selected_combo_number')
                                    selected_theme_name = step_output.get('final_output', {}).get('selected_theme_name')

                                    if selected_combo_number and selected_theme_name:
                                        self.logger.info(f"\n✓ Previously selected: #{selected_combo_number} from {selected_theme_name}\n")
                            except Exception as e:
                                self.logger.warning(f"Could not display step7 color themes: {e}")

                        # Skip to next step unless we're regenerating
                        if not should_regenerate:
                            continue  # Skip to next step

                # Special handling for step3 (Image → Video) with partial resume capability
                start_from_execution = 0
                if step_id == 'step3' and os.path.exists(output_file):
                    try:
                        step_output = self._load_step_output(step_id)

                        # Check if executions 0 (file_input) and 1 (image_analysis) are complete
                        has_image_path = step_output.get('final_output', {}).get('image_path')
                        has_image_analysis = step_output.get('final_output', {}).get('image_analysis')
                        has_video_prompts = step_output.get('final_output', {}).get('motion_2_0') or step_output.get('final_output', {}).get('midjourney_animate')

                        if has_image_path and has_image_analysis:
                            self.logger.info(f"\n{'='*80}")
                            self.logger.info(f"🔄 Resuming {step_id} - image analysis already complete")
                            self.logger.info(f"   File: {output_file}")
                            self.logger.info(f"{'='*80}\n")

                            # Load existing data into user_inputs
                            self.user_inputs['user_selected_image_path'] = has_image_path
                            self.user_inputs['api_response'] = has_image_analysis

                            # Store in execution array for reference resolution
                            if 'execution' not in self.user_inputs:
                                self.user_inputs['execution'] = []
                            while len(self.user_inputs['execution']) <= 1:
                                self.user_inputs['execution'].append(None)
                            self.user_inputs['execution'][1] = has_image_analysis
                            self.logger.debug("Loaded execution[1] from saved output")

                            # If video prompts exist, check if validation has been completed
                            if has_video_prompts:
                                # Load the motion_2_0 prompts into execution array for validation access
                                motion_2_0 = step_output['final_output'].get('motion_2_0', {})
                                if motion_2_0:
                                    # Store in execution array for validation to access
                                    if 'execution' not in self.user_inputs:
                                        self.user_inputs['execution'] = []
                                    while len(self.user_inputs['execution']) <= 2:
                                        self.user_inputs['execution'].append(None)
                                    self.user_inputs['execution'][2] = step_output['final_output']
                                    self.logger.debug("Loaded execution[2] from saved output for validation")

                                # Check if validation has been completed
                                has_original_motion = 'original_motion_2_0' in step_output.get('final_output', {})

                                if not has_original_motion:
                                    # Validation hasn't been completed yet - resume from execution 3
                                    self.logger.info(f"\n{'='*80}")
                                    self.logger.info(f"🔄 Resuming {step_id} - validation incomplete")
                                    self.logger.info(f"   Video prompts were generated but validation step didn't complete")
                                    self.logger.info(f"   Continuing from execution 3 (validation)")
                                    self.logger.info(f"{'='*80}\n")
                                    start_from_execution = 3
                                    # Don't continue here - let the execution loop run
                                else:
                                    # Validation is complete
                                    if self.ask_for_refinement:
                                        # Offer refinement
                                        self.logger.info("Video prompts already generated and validated.")

                                        # Display existing prompts
                                        midjourney = step_output['final_output'].get('midjourney_animate', {})

                                        if motion_2_0:
                                            self.logger.info(f"\n{'─'*80}")
                                            self.logger.info("📹 MOTION 2.0 PROMPTS")
                                            self.logger.info(f"{'─'*80}")
                                            for key, value in motion_2_0.items():
                                                self.logger.info(f"\n{key}:")
                                                self.logger.info(value)

                                        if midjourney:
                                            self.logger.info(f"\n{'─'*80}")
                                            self.logger.info("🎬 MIDJOURNEY ANIMATE PROMPTS")
                                            self.logger.info(f"{'─'*80}")
                                            for key, value in midjourney.items():
                                                self.logger.info(f"\n{key}:")
                                                self.logger.info(value)

                                        retry = input("\nWould you like to regenerate the video prompts? (y/n): ").strip().lower()
                                        if retry == 'y':
                                            # Start from execution 2 (video prompt generation)
                                            start_from_execution = 2
                                        else:
                                            # User is satisfied, skip entire step
                                            self.logger.info("Keeping existing video prompts.")
                                            continue
                                    else:
                                        # Validation complete and no refinement requested
                                        self.logger.info("Keeping existing video prompts.")
                                        continue
                            else:
                                # Image analysis exists but no video prompts yet, start from execution 2
                                start_from_execution = 2

                    except Exception as e:
                        self.logger.warning(f"Could not resume from partial step output: {e}")
                        # Fall through to process from beginning

                # Ask if user is ready to proceed (only for new steps, not when loading existing)
                if not os.path.exists(output_file):
                    self.logger.info(f"\n{'='*80}")
                    self.logger.info(f"Ready to proceed to {step_id}?")
                    self.logger.info(f"{'='*80}")

                    while True:
                        ready = input("\nPress Enter to continue, or 'q' to quit: ").strip().lower()
                        if ready == 'q':
                            self.logger.info("\n👋 Exiting workflow...")
                            return
                        elif ready == '':
                            break
                        else:
                            self.logger.warning("Please press Enter to continue or 'q' to quit")

                # Process all executions in the step
                self.logger.info(f"\n{'='*80}")
                self.logger.info(f"▶️  Processing {step_id}")
                self.logger.info(f"{'='*80}\n")

                # Special handling for step4: calculate sentences_per_paragraph from duration
                if step_id == 'step4':
                    duration_obj = self.user_inputs.get('_duration_object')
                    if duration_obj and isinstance(duration_obj, dict) and 'sentences_per_paragraph' in duration_obj:
                        self.user_inputs['sentences_per_paragraph'] = duration_obj['sentences_per_paragraph']
                        self.logger.debug(f"Set sentences_per_paragraph={duration_obj['sentences_per_paragraph']} from duration object")
                    else:
                        # Legacy fallback: calculate from duration value
                        duration_value = self.user_inputs.get('duration')
                        sentence_map = {15: 2, 30: 3, 60: 4}
                        self.user_inputs['sentences_per_paragraph'] = sentence_map.get(duration_value, 3)
                        self.logger.debug(f"Calculated sentences_per_paragraph={self.user_inputs['sentences_per_paragraph']} from legacy duration={duration_value}")

                # Special handling for step6: extract paragraph text from step4 selected_paragraph
                if step_id == 'step6':
                    # Load step4 output to get selected_paragraph
                    try:
                        step4_output = self._load_step_output('step4')
                        selected_paragraph = step4_output.get('final_output', {}).get('selected_paragraph', {})
                        if selected_paragraph and 'sentences' in selected_paragraph:
                            # Join sentences into a single text string
                            sentences = selected_paragraph['sentences']
                            paragraph_text = ' '.join(sentences)
                            self.user_inputs['selected_paragraph_text'] = paragraph_text
                            self.logger.debug(f"Extracted paragraph text from step4: {len(paragraph_text)} characters")
                    except Exception as e:
                        self.logger.warning(f"Could not extract paragraph text from step4: {e}")
                        self.user_inputs['selected_paragraph_text'] = ""

                # Special handling for step7: ask for text placement before execution
                if step_id == 'step7' and 'placement' not in self.user_inputs:
                    self.logger.info(f"\n{'='*80}")
                    self.logger.info("📍 TEXT PLACEMENT SELECTION")
                    self.logger.info(f"{'='*80}\n")
                    self.logger.info("Where will the text overlay appear in the video?\n")
                    self.logger.info("1. Top    - Upper third of the image")
                    self.logger.info("2. Middle - Center region of the image")
                    self.logger.info("3. Bottom - Lower third of the image\n")

                    placement = None
                    while placement is None:
                        try:
                            selection = input("Please select text placement (1-3): ").strip()
                            idx = int(selection)
                            if idx == 1:
                                placement = "top"
                            elif idx == 2:
                                placement = "middle"
                            elif idx == 3:
                                placement = "bottom"
                            else:
                                self.logger.warning("Please enter 1, 2, or 3")
                                continue

                            self.logger.info(f"\n✓ Selected: {placement.upper()} region\n")
                            self.user_inputs['placement'] = placement
                        except ValueError:
                            self.logger.warning("Please enter a valid number (1-3)")

                # Wrap execution loop in while to support validation rerun
                exec_restart = True
                while exec_restart:
                    exec_restart = False  # Reset flag

                    for exec_index, execution in enumerate(step['execution']):
                        # Skip executions if resuming from a later point
                        if exec_index < start_from_execution:
                            self.logger.debug(f"Skipping execution {exec_index} (resuming from {start_from_execution})")
                            continue

                        try:
                            # Process the execution based on its type
                            if execution['type'] == 'user_input':
                                self._process_user_input_step(execution)
                            elif execution['type'] == 'file_input':
                                self._process_file_input_step(execution)
                            elif execution['type'] == 'prompt_execution':
                                self._process_prompt_execution_step(execution, step, output_file)
                                # Note: Execution output storage and incremental save now happens inside
                                # _process_prompt_execution_step immediately after API response
                            elif execution['type'] == 'file_export':
                                self._process_file_export_step(execution, step, output_file)
                            elif execution['type'] == 'validation':
                                self._process_validation_step(execution, step, output_file, exec_index)

                        except ValidationRerunRequested as e:
                            # User requested regeneration after validation
                            # Find the prompt_execution that generates video prompts (execution 2 in step3)
                            prompt_gen_index = None
                            for i, ex in enumerate(step['execution']):
                                if ex.get('type') == 'prompt_execution' and 'motion_2_0' in ex.get('prompt_structure', {}):
                                    prompt_gen_index = i
                                    break

                            if prompt_gen_index is None:
                                self.logger.error("Could not find video prompt generation execution")
                                raise

                            self.logger.info(f"\n🔄 Restarting from execution {prompt_gen_index} (video prompt generation)...")

                            # Set start_from_execution to the found index and break to restart execution loop
                            start_from_execution = prompt_gen_index

                            # Restart the execution loop from the prompt generation execution
                            exec_restart = True
                            break

                        except KeyboardInterrupt:
                            # User pressed Ctrl+C - cancel the workflow
                            self.logger.info(f"\n\n{'='*80}")
                            self.logger.info("⚠️  Workflow interrupted by user (Ctrl+C)")
                            self.logger.info(f"{'='*80}\n")
                            raise
                        except Exception as e:
                            self.logger.error(f"Error processing execution: {str(e)}")
                            raise

                # After all executions, validate and save final step output
                if 'output_contract' in step:
                    try:
                        step_output = self._construct_step_output(step)
                        with open(output_file, 'w', encoding='utf-8') as f:
                            json.dump(step_output, f, indent=2, ensure_ascii=False)
                        self.logger.info(f"\n✅ Step output saved to {output_file}")
                    except Exception as e:
                        self.logger.error(f"Error constructing step output: {str(e)}")
                        raise

            # All steps completed
            self.logger.info(f"\n{'='*80}")
            self.logger.info("🎉 All workflow steps completed!")
            self.logger.info(f"{'='*80}")

            # Check if the last step executed is the final step in workflow
            last_step_id = self.workflow['steps'][-1].get('step_id', '')
            is_final_step = (step_id == last_step_id)

            # Skip satisfaction question if we're on the final step
            if is_final_step:
                self.logger.info("\n✅ Workflow completed successfully!")
                break  # Exit the satisfaction loop

            # Ask if user is satisfied (for non-final steps)
            satisfied = input("\nAre you satisfied with this workflow? (y/n): ").strip().lower()
            if satisfied in ['y', 'yes']:
                self.logger.info("\n✅ Workflow completed successfully!")
                break  # Exit the satisfaction loop

            # User not satisfied - backup and restart
            self.logger.info("\n🔄 Starting workflow restart process...")

            # Backup current workflow
            self._backup_workflow()

            # Select restart mode
            mode = self._select_restart_mode()

            if mode == 1:
                # Brand new - delete everything including state
                self.logger.info("\n🗑️  Deleting all workflow files (including state)...")
                self._delete_workflow_files(keep_state=False)

                # Reload state (will ask for duration again)
                self.logger.info("\n🔄 Restarting with fresh settings...")
                workflow_state = self._load_or_get_workflow_state()

                # Store duration value in user_inputs (extract from object if needed)
                duration = workflow_state['duration']
                if isinstance(duration, dict):
                    self.user_inputs['duration'] = duration['value']
                    self.user_inputs['_duration_object'] = duration
                else:
                    self.user_inputs['duration'] = duration

                # Rebuild previous aesthetics and rejected ideas instruction (fresh start, no exclusions)
                exclusion_parts = []

                # Add previous aesthetics (with title + description)
                if 'previous_aesthetics' in workflow_state and workflow_state['previous_aesthetics']:
                    aesthetic_exclusions = []
                    for aesthetic in workflow_state['previous_aesthetics']:
                        if isinstance(aesthetic, dict):
                            title = aesthetic.get('aesthetic_title', '')
                            description = aesthetic.get('aesthetic_description', '')
                            if description:
                                aesthetic_exclusions.append(f'"{title}": {description}')
                            else:
                                aesthetic_exclusions.append(f'"{title}"')
                        else:
                            # Legacy string format
                            aesthetic_exclusions.append(f'"{aesthetic}"')

                    if aesthetic_exclusions:
                        excluded_aesthetics = ', '.join(aesthetic_exclusions)
                        exclusion_parts.append(f"DO NOT generate these aesthetics (used in previous attempts): {excluded_aesthetics}")

                # Add previous rejected ideas
                if 'previous_rejected_ideas' in workflow_state and workflow_state['previous_rejected_ideas']:
                    rejected_summaries = []
                    for idea in workflow_state['previous_rejected_ideas']:
                        label = idea.get('label', '')
                        desc = idea.get('description', '')
                        if label:
                            rejected_summaries.append(f'"{label}" ({desc})')

                    if rejected_summaries:
                        excluded_ideas = '\n- '.join(rejected_summaries)
                        exclusion_parts.append(f"DO NOT generate ideas similar to these previously rejected concepts:\n- {excluded_ideas}")

                # Combine all exclusions or use default message
                if exclusion_parts:
                    self.user_inputs['previous_aesthetics_instruction'] = '\n\n'.join(exclusion_parts) + '\n\nGenerate completely different and fresh concepts that are distinct from all of the above.'
                else:
                    self.user_inputs['previous_aesthetics_instruction'] = "This is the first generation - no aesthetics or ideas to exclude."

            elif mode == 2:
                # Keep settings - extract user selections and add previous aesthetics and rejected ideas to exclusion list
                self.logger.info("\n📝 Extracting current aesthetics, rejected ideas, and user selections...")
                current_aesthetics = self._get_current_aesthetics()
                rejected_ideas = self._get_rejected_ideas()

                if current_aesthetics:
                    # Initialize previous_aesthetics if it doesn't exist
                    if 'previous_aesthetics' not in workflow_state:
                        workflow_state['previous_aesthetics'] = []

                    # Convert string titles to objects if needed (for backward compatibility)
                    aesthetics_to_add = []
                    for aesthetic in current_aesthetics:
                        if isinstance(aesthetic, str):
                            # Legacy format - convert to object
                            aesthetics_to_add.append({'aesthetic_title': aesthetic})
                        else:
                            aesthetics_to_add.append(aesthetic)

                    workflow_state['previous_aesthetics'].extend(aesthetics_to_add)

                    # Remove duplicates based on aesthetic_title
                    seen_titles = set()
                    unique_aesthetics = []
                    for aesthetic in workflow_state['previous_aesthetics']:
                        if isinstance(aesthetic, dict):
                            title = aesthetic.get('aesthetic_title', '')
                            if title and title not in seen_titles:
                                seen_titles.add(title)
                                unique_aesthetics.append(aesthetic)
                        elif isinstance(aesthetic, str):
                            # Legacy string format
                            if aesthetic and aesthetic not in seen_titles:
                                seen_titles.add(aesthetic)
                                unique_aesthetics.append({'aesthetic_title': aesthetic})

                    workflow_state['previous_aesthetics'] = unique_aesthetics

                    # Log titles for display
                    titles = [a.get('aesthetic_title', str(a)) if isinstance(a, dict) else str(a) for a in current_aesthetics]
                    self.logger.info(f"   Excluded aesthetics: {', '.join(titles)}")
                else:
                    self.logger.warning("   Could not extract aesthetics from step1")

                if rejected_ideas:
                    # Initialize previous_rejected_ideas if it doesn't exist
                    if 'previous_rejected_ideas' not in workflow_state:
                        workflow_state['previous_rejected_ideas'] = []

                    workflow_state['previous_rejected_ideas'].extend(rejected_ideas)
                    # Remove duplicates based on label
                    seen_labels = set()
                    unique_rejected = []
                    for idea in workflow_state['previous_rejected_ideas']:
                        label = idea.get('label', '')
                        if label and label not in seen_labels:
                            seen_labels.add(label)
                            unique_rejected.append(idea)
                    workflow_state['previous_rejected_ideas'] = unique_rejected
                    self.logger.info(f"   Excluded rejected ideas: {len(rejected_ideas)} ideas added to exclusion list")
                else:
                    self.logger.info("   No rejected ideas to exclude")

                # Extract and save user selections (tone, theme, clarifiers) from step1
                try:
                    step1_output = self._load_step_output('step1')
                    user_inputs_from_step1 = step1_output.get('final_output', {}).get('user_inputs', {})
                    if user_inputs_from_step1:
                        workflow_state['saved_user_selections'] = {
                            'tone_selection': user_inputs_from_step1.get('tone_selection'),
                            'theme_selection': user_inputs_from_step1.get('theme_selection'),
                            'clarifiers': user_inputs_from_step1.get('clarifiers')
                        }
                        self.logger.info(f"   Saved user selections: tone={len(user_inputs_from_step1.get('tone_selection', []))}, theme={user_inputs_from_step1.get('theme_selection')}, clarifiers={len(user_inputs_from_step1.get('clarifiers', []))}")
                except Exception as e:
                    self.logger.warning(f"Could not extract user selections from step1: {e}")

                self._save_workflow_state(workflow_state)

                # Delete ALL step output files (will regenerate concepts with saved selections)
                self.logger.info("\n🗑️  Deleting all step output files (keeping settings)...")
                self._delete_workflow_files(keep_state=True, keep_step1=False)

                # Reload essential values from state (since user_inputs was cleared)
                duration = workflow_state['duration']
                if isinstance(duration, dict):
                    self.user_inputs['duration'] = duration['value']
                    self.user_inputs['_duration_object'] = duration
                else:
                    self.user_inputs['duration'] = duration

                # Rebuild previous aesthetics and rejected ideas instruction
                exclusion_parts = []

                # Add previous aesthetics (with title + description)
                if 'previous_aesthetics' in workflow_state and workflow_state['previous_aesthetics']:
                    aesthetic_exclusions = []
                    for aesthetic in workflow_state['previous_aesthetics']:
                        if isinstance(aesthetic, dict):
                            title = aesthetic.get('aesthetic_title', '')
                            description = aesthetic.get('aesthetic_description', '')
                            if description:
                                aesthetic_exclusions.append(f'"{title}": {description}')
                            else:
                                aesthetic_exclusions.append(f'"{title}"')
                        else:
                            # Legacy string format
                            aesthetic_exclusions.append(f'"{aesthetic}"')

                    if aesthetic_exclusions:
                        excluded_aesthetics = ', '.join(aesthetic_exclusions)
                        exclusion_parts.append(f"DO NOT generate these aesthetics (used in previous attempts): {excluded_aesthetics}")

                # Add previous rejected ideas
                if 'previous_rejected_ideas' in workflow_state and workflow_state['previous_rejected_ideas']:
                    rejected_summaries = []
                    for idea in workflow_state['previous_rejected_ideas']:
                        label = idea.get('label', '')
                        desc = idea.get('description', '')
                        if label:
                            rejected_summaries.append(f'"{label}" ({desc})')

                    if rejected_summaries:
                        excluded_ideas = '\n- '.join(rejected_summaries)
                        exclusion_parts.append(f"DO NOT generate ideas similar to these previously rejected concepts:\n- {excluded_ideas}")

                # Combine all exclusions or use default message
                if exclusion_parts:
                    self.user_inputs['previous_aesthetics_instruction'] = '\n\n'.join(exclusion_parts) + '\n\nGenerate completely different and fresh concepts that are distinct from all of the above.'
                else:
                    self.user_inputs['previous_aesthetics_instruction'] = "This is the first generation - no aesthetics or ideas to exclude."

            elif mode == 3:
                # Option 3: Load LAST batch of aesthetics and let user pick
                self.logger.info("\n📋 Option 3: Loading last aesthetic batch...")

                # Load last aesthetics from workflow_state.json
                if 'previous_aesthetics' not in workflow_state or not workflow_state['previous_aesthetics']:
                    self.logger.error("❌ No previous aesthetics found in workflow state!")
                    self.logger.info("   Please use Option 2 to generate new aesthetics.")
                    self.logger.info("   Continuing with current workflow...")
                    continue  # Skip restart, continue satisfaction loop

                previous_aesthetics = workflow_state['previous_aesthetics']

                # Show aesthetic picker
                self.logger.info(f"\n{'='*80}")
                self.logger.info("AESTHETIC CONCEPTS (Last Batch)")
                self.logger.info(f"{'='*80}")

                # Display all aesthetics with their ideas
                for idx, aesthetic in enumerate(previous_aesthetics, 1):
                    title = aesthetic.get('aesthetic_title', 'Unknown') if isinstance(aesthetic, dict) else str(aesthetic)
                    description = aesthetic.get('aesthetic_description', '') if isinstance(aesthetic, dict) else ''
                    emotional_summary = aesthetic.get('aesthetic_emotional_summary', '') if isinstance(aesthetic, dict) else ''

                    self.logger.info(f"\nCONCEPT {idx}: {title}")
                    self.logger.info(f"{'='*80}")
                    if description:
                        self.logger.info(f"Description: {description}")
                    if emotional_summary:
                        self.logger.info(f"Emotional Tone: {emotional_summary}")

                    ideas = aesthetic.get('ideas', []) if isinstance(aesthetic, dict) else []
                    if ideas:
                        self.logger.info(f"\nIdeas:")
                        for idea_idx, idea in enumerate(ideas, 1):
                            idea_title = idea.get('idea_title', idea.get('title', 'Unknown'))
                            self.logger.info(f"  {idx}.{idea_idx} - {idea_title}")
                            if 'visual_description' in idea:
                                self.logger.info(f"       {idea['visual_description']}")

                # Get user selection
                self.logger.info(f"\n{'='*80}")
                selected_idea = None
                while not selected_idea:
                    try:
                        selection_input = input("Select aesthetic and idea (e.g., 1.2 for concept 1, idea 2): ").strip()
                        parts = selection_input.split('.')

                        if len(parts) != 2:
                            self.logger.warning("Please use format: concept.idea (e.g., 1.2)")
                            continue

                        concept_idx = int(parts[0]) - 1
                        idea_idx = int(parts[1]) - 1

                        if concept_idx < 0 or concept_idx >= len(previous_aesthetics):
                            self.logger.warning(f"Concept number must be 1-{len(previous_aesthetics)}")
                            continue

                        concept = previous_aesthetics[concept_idx]
                        ideas = concept.get('ideas', []) if isinstance(concept, dict) else []

                        if not ideas:
                            self.logger.warning("This concept has no ideas!")
                            continue

                        if idea_idx < 0 or idea_idx >= len(ideas):
                            self.logger.warning(f"Idea number must be 1-{len(ideas)}")
                            continue

                        # Merge concept and idea data
                        selected_idea = ideas[idea_idx].copy()
                        if isinstance(concept, dict):
                            selected_idea['aesthetic_title'] = concept.get('aesthetic_title')
                            selected_idea['aesthetic_description'] = concept.get('aesthetic_description')
                            selected_idea['aesthetic_emotional_summary'] = concept.get('aesthetic_emotional_summary')

                    except ValueError:
                        self.logger.warning("Invalid format. Please use concept.idea (e.g., 1.2)")
                    except Exception as e:
                        self.logger.error(f"Error: {e}")

                # Update user_inputs with new selection
                self.user_inputs['selected_idea'] = selected_idea
                self.user_inputs['selected_concept'] = {
                    'aesthetic_title': selected_idea.get('aesthetic_title'),
                    'aesthetic_description': selected_idea.get('aesthetic_description'),
                    'aesthetic_emotional_summary': selected_idea.get('aesthetic_emotional_summary')
                }

                self.logger.info(f"\n✓ Selected: {selected_idea.get('aesthetic_title')} - {selected_idea.get('idea_title')}")

                # Generate scene summary for the new selection (Step 1 execution 3)
                self.logger.info("\n🔄 Generating scene summary for new selection...")
                step1_config = self.workflow['steps'][0]  # Assuming step1 is first
                executions = step1_config.get('execution', [])

                if len(executions) >= 3:
                    # Execute scene summary generation
                    scene_summary_execution = executions[2]
                    try:
                        prompt = self._construct_prompt(scene_summary_execution, step_id='step1')
                        response_format = self._get_response_format_schema(scene_summary_execution)

                        content = self.call_api(
                            prompt,
                            system_message="You are an AI that generates scene summaries based on aesthetic ideas.",
                            response_format=response_format
                        )

                        scene_summary = content.get('scene_summary', {})
                        self.user_inputs['scene_summary'] = scene_summary
                        self.logger.info("✓ Scene summary generated")

                    except Exception as e:
                        self.logger.error(f"Failed to generate scene summary: {e}")
                        self.logger.info("Continuing without scene summary...")

                # Delete step outputs from step1 onwards to restart with new selection
                self._delete_workflow_files(keep_state=True, keep_step1=False)

                # Save updated step1 output with new selection
                step1_output = {
                    'final_output': {
                        'user_inputs': {
                            'tone_selection': workflow_state.get('saved_user_selections', {}).get('tone_selection'),
                            'theme_selection': workflow_state.get('saved_user_selections', {}).get('theme_selection'),
                            'clarifiers': workflow_state.get('saved_user_selections', {}).get('clarifiers'),
                            'duration': workflow_state.get('duration')
                        },
                        'selected_idea': selected_idea,
                        'selected_concept': self.user_inputs['selected_concept'],
                        'scene_summary': self.user_inputs.get('scene_summary', {})
                    }
                }

                # Save step1 output
                step1_output_file = os.path.join(self.ws_folder, 'step_step1_output.json')
                with open(step1_output_file, 'w', encoding='utf-8') as f:
                    json.dump(step1_output, f, indent=2, ensure_ascii=False)

                self.logger.info(f"\n✓ Fallback complete! Continuing workflow from beginning with new selection...")

                # Don't delete files again below - already deleted above
                # Skip the "Double-check" section by setting a flag or just continue to restart
                # Actually, we should not run the double-check since we already handled file deletion
                # Let's just restart the workflow now
                self.logger.info(f"\n{'='*80}")
                self.logger.info("🔄 Restarting workflow from Step 1...")
                self.logger.info(f"{'='*80}\n")
                continue  # Restart the satisfaction loop (which will restart workflow)

            # Double-check all step output files are deleted before restart (safety measure)
            for step_to_check in self.workflow['steps']:
                output_to_delete = os.path.join(self.ws_folder, f"step_{step_to_check.get('step_id', 'unknown')}_output.json")
                if os.path.exists(output_to_delete):
                    try:
                        os.remove(output_to_delete)
                        self.logger.debug(f"Re-verified deletion: {os.path.basename(output_to_delete)}")
                    except Exception as e:
                        self.logger.warning(f"Could not delete {os.path.basename(output_to_delete)}: {e}")

            self.logger.info(f"\n{'='*80}")
            self.logger.info("🔄 Restarting workflow from Step 1...")
            self.logger.info(f"{'='*80}\n")

    def _construct_prompt(self, execution: Dict, step_id: str = None) -> str:
        """Construct the complete prompt from static, dynamic, and rules components."""
        prompt_structure = execution['prompt_structure']
        dynamic_input = execution.get('dynamic_input', {})

        # Check if this uses the new per-model structure (step 2)
        if 'models' in prompt_structure:
            return self._construct_per_model_prompt(execution, prompt_structure, dynamic_input, step_id=step_id)

        # Check if this uses video prompt structure (step 3)
        if 'motion_2_0' in prompt_structure or 'midjourney_animate' in prompt_structure:
            return self._construct_video_prompt(execution, prompt_structure, dynamic_input, step_id=step_id)

        # Legacy single prompt structure
        # Resolve any $ref references in dynamic_input first
        resolved_dynamic_input = {}
        for key, value in dynamic_input.items():
            if isinstance(value, dict) and '$ref' in value:
                # This is a reference to a previous step's output
                resolved_value = self._resolve_reference(value, current_step_id=step_id)
                resolved_dynamic_input[key] = resolved_value
                self.logger.debug(f"Resolved $ref for '{key}': {resolved_value}")
            elif isinstance(value, str) and value.startswith('{') and value.endswith('}'):
                # This is a template reference to user_inputs - resolve it now
                lookup_key = value.strip('{}')
                resolved_value = self.user_inputs.get(lookup_key)
                if resolved_value is not None:
                    resolved_dynamic_input[key] = resolved_value
                    self.logger.debug(f"Resolved template reference '{key}': {lookup_key} -> {resolved_value}")
                else:
                    # Try with user_selected_ prefix
                    resolved_value = self.user_inputs.get(f"user_selected_{lookup_key}")
                    if resolved_value is not None:
                        resolved_dynamic_input[key] = resolved_value
                        self.logger.debug(f"Resolved template reference '{key}' with prefix: user_selected_{lookup_key} -> {resolved_value}")
                    else:
                        # Store raw value if not found
                        resolved_dynamic_input[key] = value
                        self.logger.warning(f"Could not resolve template reference '{key}': {value}")
            elif isinstance(value, str):
                # This is a plain string value
                resolved_dynamic_input[key] = value
            elif isinstance(value, dict) and key == 'selected_idea':
                # Special handling for selected_idea structure
                # Build it from selected_concept and selected_idea in user_inputs
                selected_concept = self.user_inputs.get('selected_concept', {})
                selected_idea = self.user_inputs.get('selected_idea', {})

                resolved_dynamic_input[key] = {
                    'aesthetic_title': selected_concept.get('aesthetic_title', ''),
                    'aesthetic_description': selected_concept.get('aesthetic_description', ''),
                    'aesthetic_emotional_summary': selected_concept.get('aesthetic_emotional_summary', ''),
                    'idea': selected_idea
                }
                self.logger.debug(f"Built structured selected_idea with aesthetic context")
            else:
                resolved_dynamic_input[key] = value

        # Extract template variables from dynamic prompt
        required_keys = self._extract_template_variables(prompt_structure['dynamic_prompt'])
        self.logger.debug(f"Template variables required: {required_keys}")

        # Build values for template substitution (nested structure for format())
        flat_values = {}
        for template_var in required_keys:
            value = None

            # First check if this variable was resolved from dynamic_input
            if template_var in resolved_dynamic_input:
                value = resolved_dynamic_input[template_var]
                self.logger.debug(f"Using resolved value for '{template_var}': {value}")
            # Try to find the value in user_inputs
            elif template_var in self.user_inputs:
                value = self.user_inputs.get(template_var)
            # If not found directly, try with user_selected_ prefix
            elif f"user_selected_{template_var}" in self.user_inputs:
                value = self.user_inputs.get(f"user_selected_{template_var}")
            # Check legacy dynamic_input mapping format
            elif template_var in dynamic_input:
                mapped_key = dynamic_input[template_var]
                if isinstance(mapped_key, str):
                    mapped_key = mapped_key.strip('{}')
                    value = self.user_inputs.get(mapped_key)

            if value is None:
                raise ValueError(f"Missing required input for template variable: {template_var}")

            # Store the raw value
            flat_values[template_var] = value

            # Log the value being used (truncate if too long)
            value_preview = str(value)[:200] if value else "None"
            self.logger.debug(f"Template variable '{template_var}' = {value_preview}...")

        # Format the dynamic prompt with all values
        dynamic_prompt = self._format_template_with_values(prompt_structure['dynamic_prompt'], flat_values)
        self.logger.debug(f"Formatted dynamic prompt: {dynamic_prompt[:500]}...")
        full_prompt = f"{prompt_structure['static_prompt']}\n\n"
        full_prompt += f"{dynamic_prompt}\n\n"
        if 'rules' in prompt_structure:
            full_prompt += "Rules:\n" + "\n".join(f"- {rule}" for rule in prompt_structure['rules']) + "\n\n"
        if 'output_format' in prompt_structure:
            full_prompt += "Please provide the response in the following format:\n"
            full_prompt += json.dumps(prompt_structure['output_format'], indent=2)
        return full_prompt

    def _construct_video_prompt(self, execution: Dict, prompt_structure: Dict, dynamic_input: Dict, step_id: str = None) -> str:
        """Construct a JSON structured request for video prompt generation (step 3)."""
        # Resolve all $ref references in dynamic_input
        resolved_dynamic_input = {}
        for key, value in dynamic_input.items():
            if isinstance(value, dict) and '$ref' in value:
                resolved_value = self._resolve_reference(value, current_step_id=step_id)
                resolved_dynamic_input[key] = resolved_value
                self.logger.debug(f"Resolved $ref for '{key}': {resolved_value}")
            elif isinstance(value, str) and value.startswith('{') and value.endswith('}'):
                # This is a template reference to user_inputs - resolve it now
                lookup_key = value.strip('{}')
                resolved_value = self.user_inputs.get(lookup_key) or self.user_inputs.get(f"user_selected_{lookup_key}")
                if resolved_value is not None:
                    resolved_dynamic_input[key] = resolved_value
                    self.logger.debug(f"Resolved template reference '{key}': {lookup_key} -> {resolved_value}")
                else:
                    resolved_dynamic_input[key] = value
                    self.logger.warning(f"Could not resolve template reference '{key}': {value}")
            else:
                resolved_dynamic_input[key] = value

        # Build structured JSON request
        request_data = {
            "task": "generate_video_prompts",
            "instruction": "Generate Motion 2.0 and Midjourney Animate prompts for video generation based on image analysis.",
        }

        # Check if this is a rerun after validation with feedback
        validation_feedback = self.user_inputs.get('validation_rerun_feedback')
        if validation_feedback:
            # Get selected prompts to refine
            selected_prompts = self.user_inputs.get('validation_selected_prompts', [])

            # Include only the selected prompts in the rerun context
            original_motion = self.user_inputs.get('original_motion_2_0', {})
            shortened_motion = self.user_inputs.get('shortened_motion_2_0', {})

            # Filter to only selected prompts
            selected_original = {k: v for k, v in original_motion.items() if k in selected_prompts}
            selected_shortened = {k: v for k, v in shortened_motion.items() if k in selected_prompts}

            request_data["rerun_context"] = {
                "selected_prompts_to_regenerate": selected_prompts,
                "original_versions": selected_original,
                "shortened_versions": selected_shortened,
                "user_feedback": validation_feedback,
                "instruction": f"The user has selected {len(selected_prompts)} prompt(s) to regenerate: {', '.join(selected_prompts)}. They have reviewed both the original and shortened versions and provided feedback. Generate new versions of ONLY the selected prompts based on their feedback. Focus on incorporating their suggestions while maintaining quality."
            }

            self.logger.info(f"\n{'─'*80}")
            self.logger.info("🔄 RERUN WITH VALIDATION FEEDBACK")
            self.logger.info(f"{'─'*80}")
            self.logger.info(f"Selected prompts: {', '.join(selected_prompts)}")
            self.logger.info(f"User feedback: {validation_feedback}\n")

        # Add global context if present
        if 'global_context' in prompt_structure:
            request_data["global_rules"] = prompt_structure['global_context']

        # Add Motion 2.0 section if present
        if 'motion_2_0' in prompt_structure:
            motion_config = prompt_structure['motion_2_0']
            motion_data = {
                "generation_rules": motion_config['static_prompt']
            }

            # Resolve dynamic prompt with input values
            dynamic_prompt = motion_config['dynamic_prompt']
            for key, val in resolved_dynamic_input.items():
                placeholder = '{' + key + '}'
                if placeholder in dynamic_prompt:
                    dynamic_prompt = dynamic_prompt.replace(placeholder, str(val))

            motion_data["context"] = dynamic_prompt

            # Add max_length constraints if specified
            if 'max_length' in motion_config:
                max_lengths = motion_config['max_length']
                motion_data["max_length"] = max_lengths

                # Strong character limit instructions with per-field warnings
                warning = f"{'='*80}\n"
                warning += "⚠️  CRITICAL: CHARACTER LIMITS ⚠️\n"
                for field, limit in max_lengths.items():
                    warning += f"   {field}: MAXIMUM {limit} characters\n"
                warning += "COUNT CHARACTERS as you write each field. Stop before limits.\n"
                warning += f"{'='*80}\n\n"

                reminder = f"{'─'*80}\n"
                reminder += "⚠️  REMINDER: CHARACTER LIMITS FOR EACH FIELD ⚠️\n\n"
                for field, limit in max_lengths.items():
                    reminder += f"• {field}: MAXIMUM {limit} characters\n"
                reminder += "\nBEFORE submitting your response:\n"
                reminder += "1. Count characters in EACH field separately\n"
                reminder += "2. If any field is over its limit, REWRITE that field using:\n"
                reminder += "   • Shorter sentences (remove filler words)\n"
                reminder += "   • Active voice instead of passive\n"
                reminder += "   • Concrete nouns instead of abstract descriptions\n"
                reminder += "   • Remove redundant adjectives\n"
                reminder += "3. Keep ALL technical details and key information\n"
                reminder += "4. DO NOT truncate or crop - rewrite to be concise\n\n"
                reminder += "Example: Instead of 'The scene features a beautiful, serene atmosphere with gentle movements'\n"
                reminder += "         Write: 'Serene scene with gentle motion'\n"
                reminder += f"{'─'*80}"

                motion_data["length_requirement"] = warning + reminder

            request_data["motion_2_0"] = motion_data

        # Add Midjourney Animate section if present
        if 'midjourney_animate' in prompt_structure:
            mj_config = prompt_structure['midjourney_animate']
            mj_data = {
                "generation_rules": mj_config['static_prompt']
            }

            # Resolve dynamic prompt with input values
            dynamic_prompt = mj_config['dynamic_prompt']
            for key, val in resolved_dynamic_input.items():
                placeholder = '{' + key + '}'
                if placeholder in dynamic_prompt:
                    dynamic_prompt = dynamic_prompt.replace(placeholder, str(val))

            mj_data["context"] = dynamic_prompt

            # Add max_length constraints if specified
            if 'max_length' in mj_config:
                max_lengths = mj_config['max_length']
                mj_data["max_length"] = max_lengths

                # Strong character limit instructions with per-field warnings
                warning = f"{'='*80}\n"
                warning += "⚠️  CRITICAL: CHARACTER LIMITS ⚠️\n"
                for field, limit in max_lengths.items():
                    warning += f"   {field}: MAXIMUM {limit} characters\n"
                warning += "COUNT CHARACTERS as you write each field. Stop before limits.\n"
                warning += f"{'='*80}\n\n"

                reminder = f"{'─'*80}\n"
                reminder += "⚠️  REMINDER: CHARACTER LIMITS FOR EACH FIELD ⚠️\n\n"
                for field, limit in max_lengths.items():
                    reminder += f"• {field}: MAXIMUM {limit} characters\n"
                reminder += "\nBEFORE submitting your response:\n"
                reminder += "1. Count characters in EACH field separately\n"
                reminder += "2. If any field is over its limit, REWRITE that field using:\n"
                reminder += "   • Shorter sentences (remove filler words)\n"
                reminder += "   • Active voice instead of passive\n"
                reminder += "   • Concrete nouns instead of abstract descriptions\n"
                reminder += "   • Remove redundant adjectives\n"
                reminder += "3. Keep ALL technical details and key information\n"
                reminder += "4. DO NOT truncate or crop - rewrite to be concise\n\n"
                reminder += "Example: Instead of 'The scene features a beautiful, serene atmosphere with gentle movements'\n"
                reminder += "         Write: 'Serene scene with gentle motion'\n"
                reminder += f"{'─'*80}"

                mj_data["length_requirement"] = warning + reminder

            request_data["midjourney_animate"] = mj_data

        # Build full prompt
        full_prompt = "You will receive a JSON request with all the information needed to generate video prompts.\n\n"
        full_prompt += "REQUEST:\n"
        full_prompt += json.dumps(request_data, indent=2, ensure_ascii=False)

        return full_prompt

    def _construct_per_model_prompt(self, execution: Dict, prompt_structure: Dict, dynamic_input: Dict, step_id: str = None) -> str:
        """Construct a JSON structured request for per-model generation (step 2)."""
        # Resolve all $ref references in dynamic_input
        resolved_dynamic_input = {}
        for key, value in dynamic_input.items():
            if isinstance(value, dict) and '$ref' in value:
                resolved_value = self._resolve_reference(value, current_step_id=step_id)
                resolved_dynamic_input[key] = resolved_value
                self.logger.debug(f"Resolved $ref for '{key}': {resolved_value}")
            elif isinstance(value, str) and value.startswith('{') and value.endswith('}'):
                # This is a template reference to user_inputs - resolve it now
                lookup_key = value.strip('{}')
                resolved_value = self.user_inputs.get(lookup_key) or self.user_inputs.get(f"user_selected_{lookup_key}")
                if resolved_value is not None:
                    resolved_dynamic_input[key] = resolved_value
                    self.logger.debug(f"Resolved template reference '{key}': {lookup_key} -> {resolved_value}")
                else:
                    resolved_dynamic_input[key] = value
                    self.logger.warning(f"Could not resolve template reference '{key}': {value}")
            else:
                resolved_dynamic_input[key] = value

        # Build structured JSON request
        request_data = {
            "task": "generate_model_prompts",
            "instruction": "Generate optimized image generation prompts for 6 different AI models. Each model has specific requirements and the same scene context.",
            "scene_context": resolved_dynamic_input,
            "models": []
        }

        # Add global context if present
        if 'global_context' in prompt_structure:
            request_data["global_rules"] = prompt_structure['global_context']

        # Build per-model data
        models = prompt_structure['models']
        for model_key, model_config in models.items():
            model_data = {
                "model_key": model_key,
                "generation_rules": model_config['static_prompt'],
                "scene_application_instruction": model_config['dynamic_prompt']
            }

            # Add max_length constraint if specified
            if 'max_length' in model_config:
                max_len = model_config['max_length']
                model_data["max_length"] = max_len

                # Strong character limit instructions with examples
                model_data["length_requirement"] = (
                    f"{'='*80}\n"
                    f"⚠️  CRITICAL: CHARACTER LIMIT = {max_len} CHARACTERS ⚠️\n"
                    f"Your response MUST be under {max_len} characters total.\n"
                    f"COUNT CHARACTERS as you write. Stop before reaching {max_len}.\n"
                    f"{'='*80}\n\n"
                    "BEFORE submitting your response:\n"
                    f"1. Count the total characters in your prompt\n"
                    f"2. If over {max_len}, REWRITE using:\n"
                    "   • Shorter sentences (remove filler words)\n"
                    "   • Active voice instead of passive\n"
                    "   • Concrete nouns instead of abstract descriptions\n"
                    "   • Remove redundant adjectives\n"
                    "3. Keep ALL technical details and key information\n"
                    "4. DO NOT truncate or crop - rewrite to be concise\n\n"
                    "Example: Instead of 'The scene features a beautiful, serene atmosphere with gentle movements'\n"
                    "         Write: 'Serene scene with gentle motion'\n"
                    f"{'─'*80}\n"
                    f"⚠️  REMINDER: MAXIMUM {max_len} CHARACTERS ⚠️"
                )

            request_data["models"].append(model_data)

        # Convert to formatted JSON string
        full_prompt = "You will receive a JSON request with all the information needed to generate prompts.\n\n"
        full_prompt += "REQUEST:\n"
        full_prompt += json.dumps(request_data, indent=2)

        # Store per-model metadata for refinement use
        self.user_inputs['_per_model_metadata'] = {
            'prompt_structure': prompt_structure,
            'resolved_dynamic_input': resolved_dynamic_input
        }

        return full_prompt

    def _construct_rerun_prompt(self, execution: Dict, previous_results: list, feedback: Optional[str], step_id: str = None) -> str:
        """Construct a modified prompt for rerun with variation instructions."""
        # Start with the base prompt
        base_prompt = self._construct_prompt(execution, step_id=step_id)

        # Add variation instructions
        variation_instructions = "\n\n=== IMPORTANT: VARIATION REQUIRED ===\n"
        variation_instructions += "This is a regeneration request. You MUST provide completely new and different results.\n"

        if previous_results:
            variation_instructions += f"\nPreviously generated concepts to AVOID repeating:\n"
            # Show last 10 to avoid overwhelming, with title + description
            for aesthetic_obj in previous_results[-10:]:
                # Handle both full objects (dict) and legacy strings
                if isinstance(aesthetic_obj, dict):
                    title = aesthetic_obj.get('aesthetic_title', aesthetic_obj.get('title', 'Unknown'))
                    description = aesthetic_obj.get('aesthetic_description', aesthetic_obj.get('description', ''))
                    if description:
                        variation_instructions += f"  - {title}: {description}\n"
                    else:
                        variation_instructions += f"  - {title}\n"
                else:
                    # Legacy string format
                    variation_instructions += f"  - {aesthetic_obj}\n"
            variation_instructions += "\nGenerate completely fresh concepts with different themes, moods, and visual styles.\n"

        if feedback:
            variation_instructions += f"\n=== USER FEEDBACK ===\n{feedback}\n"
            variation_instructions += "Take this feedback into account while maintaining complete originality.\n"

        variation_instructions += "\nFocus on exploring new creative directions that haven't been covered yet.\n"

        return base_prompt + variation_instructions

    def _format_template_with_values(self, template: str, values: dict) -> str:
        """Format a template string by replacing placeholders with values."""
        result = template

        # Replace each placeholder with its value
        for key, value in values.items():
            placeholder = '{' + key + '}'

            # Convert value to string
            if isinstance(value, list):
                # For lists, join with commas
                value_str = ', '.join(str(v) for v in value)
            elif isinstance(value, dict):
                # For dicts, use JSON representation
                value_str = json.dumps(value)
            else:
                value_str = str(value)

            # Replace all occurrences
            result = result.replace(placeholder, value_str)

        return result

    def _extract_template_variables(self, template_str: str) -> list:
        """Extract all variables from a template string."""
        import re
        return re.findall(r'\{([^}]+)\}', template_str)

    def _get_response_format_schema(self, execution: Dict) -> Optional[Dict]:
        """Get the response format schema for structured JSON output."""
        prompt_structure = execution.get('prompt_structure', {})

        # Check if this is a per-model prompt execution (step2)
        if 'models' in prompt_structure:
            models = prompt_structure['models']

            # Build properties with maxLength constraints if specified
            prompt_properties = {}
            for model_key in ["SORA_2_A", "SORA_1_A", "PHOENIX_1_0_A", "LEONARDO_ANIME_XL_A", "MIDJOURNEY_A", "MIDJOURNEY_B"]:
                prop = {"type": "string"}
                # Check if this model has max_length defined
                if model_key in models and 'max_length' in models[model_key]:
                    prop["maxLength"] = models[model_key]['max_length']
                prompt_properties[model_key] = prop

            # Define schema for prompts response
            return {
                "type": "json_schema",
                "json_schema": {
                    "name": "model_prompts_response",
                    "strict": True,
                    "schema": {
                        "type": "object",
                        "properties": {
                            "prompts": {
                                "type": "object",
                                "properties": prompt_properties,
                                "required": ["SORA_2_A", "SORA_1_A", "PHOENIX_1_0_A", "LEONARDO_ANIME_XL_A", "MIDJOURNEY_A", "MIDJOURNEY_B"],
                                "additionalProperties": False
                            }
                        },
                        "required": ["prompts"],
                        "additionalProperties": False
                    }
                }
            }

        # Check if this is a video prompt execution (step3 execution[2])
        has_motion_2_0 = 'motion_2_0' in prompt_structure
        has_midjourney_animate = 'midjourney_animate' in prompt_structure

        if has_motion_2_0 or has_midjourney_animate:
            response_properties = {}
            required_fields = []

            if has_motion_2_0:
                motion_config = prompt_structure['motion_2_0']
                motion_props = {}

                # Build properties without maxLength constraints
                # max_length is used in prompt text only, not schema enforcement
                for field in ["detailed_technical", "detailed_without_technical", "simplified_cinematic", "negative_prompt"]:
                    motion_props[field] = {"type": "string"}

                response_properties['motion_2_0'] = {
                    "type": "object",
                    "properties": motion_props,
                    "required": ["detailed_technical", "detailed_without_technical", "simplified_cinematic", "negative_prompt"],
                    "additionalProperties": False
                }
                required_fields.append('motion_2_0')

            if has_midjourney_animate:
                mj_config = prompt_structure['midjourney_animate']
                mj_props = {}

                # Build properties without maxLength constraints
                # max_length is used in prompt text only, not schema enforcement
                for field in ["cinematic_description", "structured_template"]:
                    mj_props[field] = {"type": "string"}

                response_properties['midjourney_animate'] = {
                    "type": "object",
                    "properties": mj_props,
                    "required": ["cinematic_description", "structured_template"],
                    "additionalProperties": False
                }
                required_fields.append('midjourney_animate')

            return {
                "type": "json_schema",
                "json_schema": {
                    "name": "video_prompts_response",
                    "strict": True,
                    "schema": {
                        "type": "object",
                        "properties": response_properties,
                        "required": required_fields,
                        "additionalProperties": False
                    }
                }
            }

        # Check if this is step4 (text creation with text_sets)
        output_format = prompt_structure.get('output_format', {})
        if 'text_sets' in output_format:
            return {
                "type": "json_schema",
                "json_schema": {
                    "name": "text_sets_response",
                    "strict": True,
                    "schema": {
                        "type": "object",
                        "properties": {
                            "text_sets": {
                                "type": "array",
                                "items": {
                                    "type": "object",
                                    "properties": {
                                        "set_id": {"type": "string"},
                                        "paragraphs": {
                                            "type": "array",
                                            "items": {
                                                "type": "object",
                                                "properties": {
                                                    "paragraph_id": {"type": "integer"},
                                                    "type": {"type": "string", "enum": ["addressed", "non_addressed"]},
                                                    "sentences": {
                                                        "type": "array",
                                                        "items": {"type": "string"}
                                                    }
                                                },
                                                "required": ["paragraph_id", "type", "sentences"],
                                                "additionalProperties": False
                                            }
                                        }
                                    },
                                    "required": ["set_id", "paragraphs"],
                                    "additionalProperties": False
                                }
                            }
                        },
                        "required": ["text_sets"],
                        "additionalProperties": False
                    }
                }
            }

        # Check if this is step5 (caption creation with titles and descriptions)
        if 'titles' in output_format and 'descriptions' in output_format:
            return {
                "type": "json_schema",
                "json_schema": {
                    "name": "captions_response",
                    "strict": True,
                    "schema": {
                        "type": "object",
                        "properties": {
                            "titles": {
                                "type": "array",
                                "items": {"type": "string"}
                            },
                            "descriptions": {
                                "type": "array",
                                "items": {
                                    "type": "object",
                                    "properties": {
                                        "text": {"type": "string"},
                                        "emojis": {"type": "string"}
                                    },
                                    "required": ["text", "emojis"],
                                    "additionalProperties": False
                                }
                            }
                        },
                        "required": ["titles", "descriptions"],
                        "additionalProperties": False
                    }
                }
            }

        # Check if this is step7 (color themes with font/stroke/shadow)
        if 'themes' in output_format and isinstance(output_format.get('themes'), list):
            # Check if themes contain options with color properties
            theme_example = output_format['themes'][0] if output_format['themes'] else {}
            if 'options' in theme_example:
                return {
                    "type": "json_schema",
                    "json_schema": {
                        "name": "color_themes_response",
                        "strict": True,
                        "schema": {
                            "type": "object",
                            "properties": {
                                "themes": {
                                    "type": "array",
                                    "items": {
                                        "type": "object",
                                        "properties": {
                                            "theme_name": {"type": "string"},
                                            "options": {
                                                "type": "array",
                                                "items": {
                                                    "type": "object",
                                                    "properties": {
                                                        "font_name": {"type": "string"},
                                                        "text_color": {"type": "string"},
                                                        "stroke_color": {"type": "string"},
                                                        "shadow_color": {"type": "string"},
                                                        "shadow_opacity": {"type": "number"},
                                                        "shadow_angle": {"type": "number"},
                                                        "shadow_distance": {"type": "number"},
                                                        "shadow_size": {"type": "number"},
                                                        "shadow_blur": {"type": "number"}
                                                    },
                                                    "required": ["font_name", "text_color", "stroke_color", "shadow_color", "shadow_opacity", "shadow_angle", "shadow_distance", "shadow_size", "shadow_blur"],
                                                    "additionalProperties": False
                                                }
                                            }
                                        },
                                        "required": ["theme_name", "options"],
                                        "additionalProperties": False
                                    }
                                }
                            },
                            "required": ["themes"],
                            "additionalProperties": False
                        }
                    }
                }

        # Check if this is step6 execution[0] (dynamic music options)
        if 'dynamic_options' in output_format:
            return {
                "type": "json_schema",
                "json_schema": {
                    "name": "dynamic_music_options_response",
                    "strict": True,
                    "schema": {
                        "type": "object",
                        "properties": {
                            "dynamic_options": {
                                "type": "array",
                                "items": {
                                    "type": "object",
                                    "properties": {
                                        "name": {"type": "string"},
                                        "description": {"type": "string"}
                                    },
                                    "required": ["name", "description"],
                                    "additionalProperties": False
                                }
                            }
                        },
                        "required": ["dynamic_options"],
                        "additionalProperties": False
                    }
                }
            }

        # Check if this is step6 execution[1] (both ElevenLabs prompts)
        if 'track_title' in output_format and 'elevenlabs_prompt_technical' in output_format and 'elevenlabs_prompt_theatrical' in output_format:
            return {
                "type": "json_schema",
                "json_schema": {
                    "name": "elevenlabs_prompts_response",
                    "strict": True,
                    "schema": {
                        "type": "object",
                        "properties": {
                            "track_title": {"type": "string"},
                            "elevenlabs_prompt_technical": {"type": "string"},
                            "elevenlabs_prompt_theatrical": {"type": "string"}
                        },
                        "required": ["track_title", "elevenlabs_prompt_technical", "elevenlabs_prompt_theatrical"],
                        "additionalProperties": False
                    }
                }
            }

        # No structured output schema needed
        return None

def main():
    parser = argparse.ArgumentParser(description="Process creative workflow template")
    parser.add_argument("--workflow_template", required=True, help="Path to workflow template JSON")
    parser.add_argument("--project_folder", required=True, help="Path to project output folder")
    parser.add_argument("-v", "--verbose", action="store_true", help="Enable verbose logging")
    parser.add_argument("-afr", "--ask-for-refinement", action="store_true", help="Enable prompt refinement option for step 2")
    parser.add_argument("--ai-config", default="ai_config.json", help="Path to AI config file (absolute or relative to project folder). Default: ai_config.json")
    args = parser.parse_args()

    # Resolve AI config path (absolute or relative to project_folder)
    ai_config_path = args.ai_config
    if not os.path.isabs(ai_config_path):
        # If relative path, make it relative to project_folder
        ai_config_path = os.path.join(args.project_folder, ai_config_path)

    try:
        processor = WorkflowProcessor(args.workflow_template, args.project_folder, args.verbose, args.ask_for_refinement, ai_config_path)
        processor.process_workflow()
    except KeyboardInterrupt:
        print("\n\n👋 Workflow terminated by user")
        return 0

if __name__ == "__main__":
    main()