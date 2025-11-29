"""
OpenAI API Module - Call OpenAI API for completions
"""

import os
import sys
import json
import re
import time
import threading
import base64
from datetime import datetime
from typing import Dict, Any, List
from engine.module_interface import Module, ModuleInput, ModuleOutput, ModuleExecutionError


class OpenAICallModule(Module):
    """
    Module for calling OpenAI API.

    Inputs:
        - prompt: The prompt text
        - model: OpenAI model to use (default: "gpt-4")
        - temperature: Temperature 0-2 (default: 0.7)
        - max_tokens: Maximum tokens to generate (optional)
        - response_format: Response format config (optional)
        - api_key: OpenAI API key (optional, uses OPENAI_API_KEY env var if not provided)
        - image_path: Path to image file for vision API (optional)
        - image_url: URL to image for vision API (optional)

    Outputs:
        - response: Generated text response (markdown stripped if JSON)
        - model: Model used
        - usage: Token usage information
    """

    # Class variable to track total token usage across all calls
    total_prompt_tokens = 0
    total_completion_tokens = 0
    total_tokens = 0

    @property
    def module_id(self) -> str:
        return "api.openai"

    @property
    def inputs(self) -> List[ModuleInput]:
        return [
            ModuleInput(
                name="input",
                type=None,  # Accepts string or array
                required=True,
                default=None,
                description="Input for the API - can be a string (converted to user message) or messages array"
            ),
            ModuleInput(
                name="system",
                type="string",
                required=False,
                default=None,
                description="System message (optional, ignored for o1 models)"
            ),
            ModuleInput(
                name="ai_config",
                type="object",
                required=False,
                default=None,
                description="AI configuration (model, temperature, max_tokens, etc.) - overrides global config"
            ),
            ModuleInput(
                name="api_key",
                type="string",
                required=False,
                default=None,
                description="OpenAI API key (uses OPENAI_API_KEY env var if not provided)"
            ),
            ModuleInput(
                name="image_path",
                type="string",
                required=False,
                default=None,
                description="Path to local image file for vision API (optional)"
            ),
            ModuleInput(
                name="image_url",
                type="string",
                required=False,
                default=None,
                description="URL to image for vision API (optional)"
            ),
            ModuleInput(
                name="output_schema",
                type="object",
                required=False,
                default=None,
                description="JSON schema for expected output structure (optional)"
            ),
            ModuleInput(
                name="metadata",
                type="object",
                required=False,
                default=None,
                description="Optional metadata (e.g., step_id for organizing API call logs)"
            ),
            ModuleInput(
                name="cache_system_message",
                type="boolean",
                required=False,
                default=False,
                description="Enable prompt caching for system message (24h cache retention for gpt-5)"
            ),
            ModuleInput(
                name="cache_user_prefix",
                type="boolean",
                required=False,
                default=False,
                description="Enable prompt caching for first user message content (24h cache retention for gpt-5)"
            )
        ]

    @property
    def outputs(self) -> List[ModuleOutput]:
        return [
            ModuleOutput(
                name="response",
                type="string",
                description="Generated text response"
            ),
            ModuleOutput(
                name="model",
                type="string",
                description="Model used"
            ),
            ModuleOutput(
                name="usage",
                type="object",
                description="Token usage information"
            )
        ]

    def execute(self, inputs: Dict[str, Any], context) -> Dict[str, Any]:
        """Execute OpenAI API call"""
        try:
            from openai import OpenAI
        except ImportError:
            raise ModuleExecutionError(
                self.module_id,
                "openai library not installed. Install with: pip install openai",
                None
            )

        try:
            # Get request-specific inputs
            input_data = self.get_input_value(inputs, 'input')
            system = self.get_input_value(inputs, 'system')
            api_key = self.get_input_value(inputs, 'api_key')
            # Only get image_path/image_url if explicitly in module inputs (not from global state)
            image_path = inputs.get('image_path') if 'image_path' in inputs else None
            if image_path is not None:
                image_path = self.get_input_value(inputs, 'image_path')
            image_url = inputs.get('image_url') if 'image_url' in inputs else None
            if image_url is not None:
                image_url = self.get_input_value(inputs, 'image_url')
            output_schema = self.get_input_value(inputs, 'output_schema')
            metadata = self.get_input_value(inputs, 'metadata')

            # Merge ai_config: start with global, apply module override
            global_ai_config = context.services.get('ai_config', {})
            module_ai_config = self.get_input_value(inputs, 'ai_config') or {}

            # Apply module ai_config on top of global (module overrides global)
            merged_config = {**global_ai_config, **module_ai_config}

            # Debug logging for ai_config merge
            context.logger.debug(f"Global ai_config: {global_ai_config}")
            context.logger.debug(f"Module ai_config: {module_ai_config}")
            context.logger.debug(f"Merged ai_config: {merged_config}")

            # Extract individual parameters from merged config with defaults
            model = merged_config.get('model', 'gpt-4')
            temperature = merged_config.get('temperature', 0.7)
            max_tokens = merged_config.get('max_tokens')
            response_format = merged_config.get('response_format')
            reasoning_effort = merged_config.get('reasoning_effort')

            # Load prompt caching config based on model
            caching_config = self._load_caching_config(model, context)

            # Get caching parameters: inputs override config
            cache_system_message = inputs.get('cache_system_message')
            if cache_system_message is None:
                cache_system_message = caching_config.get('cache_system_message', False)
            else:
                cache_system_message = self.get_input_value(inputs, 'cache_system_message')

            cache_user_prefix = inputs.get('cache_user_prefix')
            if cache_user_prefix is None:
                cache_user_prefix = caching_config.get('cache_user_prefix', False)
            else:
                cache_user_prefix = self.get_input_value(inputs, 'cache_user_prefix')

            # Log caching configuration
            if cache_system_message or cache_user_prefix:
                context.logger.info(
                    f"Prompt caching enabled for model '{model}': "
                    f"system={cache_system_message}, user_prefix={cache_user_prefix}"
                )

            # Extract timeout - can be a number or object with connect/read
            timeout_config = merged_config.get('timeout')
            if timeout_config is None:
                # Default timeout if not specified
                timeout = 600.0
            elif isinstance(timeout_config, dict):
                # Timeout is an object with connect/read - use as-is
                timeout = timeout_config
            else:
                # Timeout is a simple number
                timeout = timeout_config

            # Get API endpoint from config (defaults to 'completions')
            api_endpoint = merged_config.get('api_endpoint', 'completions')

            # Validate inputs
            if not input_data:
                raise ModuleExecutionError(
                    self.module_id,
                    "'input' parameter is required",
                    None
                )

            if not api_key:
                api_key = os.getenv('OPENAI_API_KEY')
                if not api_key:
                    raise ModuleExecutionError(
                        self.module_id,
                        "OpenAI API key not provided and OPENAI_API_KEY env var not set",
                        None
                    )

            # Initialize client
            client = OpenAI(
                api_key=api_key
            )

            # Build messages array from input (accepts string or array of content items)
            api_messages = []

            # Process system message first (can be string, dict, or array)
            if system and not model.startswith('o1'):
                system_content = self._build_message_content(system, context, "system")
                api_messages.append({"role": "system", "content": system_content})

            # Process input data
            if isinstance(input_data, list):
                # Input is array of content items - combine into user message
                user_content = self._build_message_content(input_data, context, "user")
                api_messages.append({"role": "user", "content": user_content})
            elif isinstance(input_data, str):
                # Input is a string - add as user message
                api_messages.append({"role": "user", "content": input_data})
            else:
                raise ModuleExecutionError(
                    self.module_id,
                    f"'input' must be a string or array, got {type(input_data)}",
                    None
                )

            # If image is provided, inject it into the first user message
            if image_path or image_url:
                # Find first user message and convert content to multipart format
                for i, msg in enumerate(api_messages):
                    if msg.get('role') == 'user':
                        current_content = msg.get('content', '')

                        # Build multipart content array (image FIRST, then text)
                        content_parts = []

                        # Add image FIRST
                        if image_path:
                            # Resolve path
                            if not os.path.isabs(image_path):
                                project_folder = context.services.get('project_folder', '.')
                                resolved_path = os.path.join(project_folder, image_path)
                                context.logger.debug(f"Resolved image path: {resolved_path}")
                            else:
                                resolved_path = image_path

                            # Encode local image file
                            image_data = self._encode_image(resolved_path, context)
                            content_parts.append({
                                "type": "image_url",
                                "image_url": {
                                    "url": f"data:image/jpeg;base64,{image_data}"
                                }
                            })
                        elif image_url:
                            # Use image URL directly
                            content_parts.append({
                                "type": "image_url",
                                "image_url": {"url": image_url}
                            })

                        # Add text content AFTER image
                        if isinstance(current_content, str):
                            content_parts.append({"type": "text", "text": current_content})
                        elif isinstance(current_content, list):
                            # Already multipart, keep existing parts
                            content_parts.extend(current_content)

                        # Update message with multipart content
                        api_messages[i]['content'] = content_parts
                        break  # Only add to first user message

            # Handle output_schema: append to the last user message if using /completions
            # For /responses, we'll handle it differently below
            if output_schema and api_endpoint == 'completions':
                # Find the last user message and append schema instruction
                for i in range(len(api_messages) - 1, -1, -1):
                    if api_messages[i].get('role') == 'user':
                        schema_text = f"\n\nPlease respond with JSON matching this schema:\n```json\n{json.dumps(output_schema, indent=2)}\n```"

                        # Handle different content types
                        content = api_messages[i]['content']
                        if isinstance(content, str):
                            api_messages[i]['content'] = content + schema_text
                        elif isinstance(content, list):
                            # For vision API with array content, append to the text part
                            for item in content:
                                if item.get('type') == 'text':
                                    item['text'] = item['text'] + schema_text
                                    break
                        break

            # Build request parameters based on API endpoint
            if api_endpoint == 'responses':
                # Responses API format
                converted_input = self._convert_messages_to_responses_input(
                    api_messages,
                    cache_system=cache_system_message,
                    cache_first_user=cache_user_prefix
                )

                request_params = {
                    "model": model,
                    "input": converted_input
                }

                # Add 24h cache retention if caching is enabled
                if cache_system_message or cache_user_prefix:
                    request_params["prompt_cache_retention"] = "24h"
                    context.logger.debug("Enabled 24h prompt caching")

                # Handle output_schema for /responses endpoint using text.format
                if output_schema:
                    # Use strict JSON schema enforcement via text.format
                    request_params["text"] = {
                        "format": {
                            "type": "json_schema",
                            "name": "output_schema",
                            "schema": output_schema,
                            "strict": True
                        }
                    }
                    context.logger.debug("Using strict JSON schema enforcement via text.format")
                elif response_format is not None and response_format.get('type') == 'json_object':
                    # Fallback: Add JSON instruction via instructions parameter when response_format is json_object
                    request_params["instructions"] = "You must respond with valid JSON only. Do not include any explanatory text, markdown code fences, or other formatting. Return only the raw JSON object that matches the schema provided in the user's prompt."
            else:
                # Chat completions format (default)
                request_params = {
                    "model": model,
                    "messages": api_messages
                }

                # Chat completions uses response_format
                # If output_schema is provided, ensure JSON mode is enabled
                if output_schema and response_format is None:
                    request_params["response_format"] = {"type": "json_object"}
                    context.logger.debug("Auto-enabling JSON mode for output_schema")
                elif response_format is not None:
                    request_params["response_format"] = response_format

            # Only add temperature for models that support it (exclude o1 and gpt-5)
            if not model.startswith('o1') and not model.startswith('gpt-5'):
                request_params["temperature"] = temperature

            if max_tokens is not None:
                request_params["max_completion_tokens" if api_endpoint == 'responses' else "max_tokens"] = int(max_tokens)

            # Add reasoning_effort if present in config
            if reasoning_effort is not None:
                request_params["reasoning_effort"] = reasoning_effort

            context.logger.debug("=== OpenAI API Request ===")
            context.logger.debug(f"Endpoint: {api_endpoint}")
            context.logger.debug(f"Model: {model}")
            context.logger.debug(f"Temperature: {temperature}")
            if max_tokens:
                context.logger.debug(f"Max tokens: {max_tokens}")
            if response_format:
                context.logger.debug(f"Response format: {response_format}")
            if reasoning_effort:
                context.logger.debug(f"Reasoning effort: {reasoning_effort}")
            if output_schema:
                context.logger.debug(f"Output schema provided (enforcing structure)")

            # Sanitize request body for logging (shorten base64 data)
            sanitized_params = self._sanitize_for_logging(request_params)
            context.logger.debug(f"Request body: {json.dumps(sanitized_params, indent=2)}")

            # Save request to file
            self._save_request(context, api_endpoint, model, temperature, max_tokens,
                             request_params, output_schema, metadata)

            # Start timer - update temp status line for single-line timer
            start_time = time.time()
            timer_running = threading.Event()
            timer_running.set()

            def show_timer():
                while timer_running.is_set():
                    elapsed = time.time() - start_time
                    # Update temp status line if router available
                    if context.router:
                        context.router.update_temp_status(f"Calling OpenAI API ({model})... {elapsed:.1f}s")
                    time.sleep(0.1)

            timer_thread = threading.Thread(target=show_timer, daemon=True)
            timer_thread.start()

            try:
                # Make API call based on endpoint
                # The timeout in the client makes this interruptible by Ctrl+C
                if api_endpoint == 'responses':
                    response = client.responses.create(**request_params)
                else:
                    response = client.chat.completions.create(**request_params)
            except KeyboardInterrupt:
                # User pressed Ctrl+C - stop timer and re-raise
                # timer_running.clear()
                # timer_thread.join(timeout=0.5)
                # if context.router:
                #     context.router.clear_temp_status()
                # context.logger.info("\nAPI call cancelled by user")
                raise  # Re-raise to propagate up to workflow_manager
            finally:
                # Stop timer
                timer_running.clear()
                timer_thread.join(timeout=0.5)
                # Clear temp status line
                if context.router:
                    context.router.clear_temp_status()

            # Calculate elapsed time
            elapsed = time.time() - start_time

            # Extract response text based on endpoint
            if api_endpoint == 'responses':
                # Responses API format: response has output array
                # Check if response used tool (function call) for JSON
                context.logger.debug(f"Response object type: {type(response)}")
                context.logger.debug(f"Response has output: {hasattr(response, 'output')}")

                if hasattr(response, 'output') and response.output:
                    # output is a list of message objects
                    last_message = response.output[-1] if isinstance(response.output, list) else response.output
                    context.logger.debug(f"Last message type: {type(last_message)}")
                    context.logger.debug(f"Last message has content: {hasattr(last_message, 'content')}")

                    # Debug: log all attributes of last_message
                    context.logger.debug(f"Last message attributes: {dir(last_message)}")

                    # Check if the message itself is a tool call (ResponseFunctionToolCall)
                    if hasattr(last_message, 'arguments') and last_message.arguments and last_message.arguments != '{}':
                        # The message IS the tool call with non-empty arguments - extract arguments directly
                        response_text = last_message.arguments
                        context.logger.debug(f"Extracted arguments from message: {response_text[:100]}...")
                    elif hasattr(last_message, 'content'):
                        # content is a list of content items
                        content_items = last_message.content if isinstance(last_message.content, list) else [last_message.content]
                        context.logger.debug(f"Content items count: {len(content_items)}")

                        # Check for tool calls (function responses with JSON)
                        text_parts = []
                        response_text = None
                        for i, item in enumerate(content_items):
                            context.logger.debug(f"Item {i} type: {type(item)}")
                            context.logger.debug(f"Item {i} has arguments: {hasattr(item, 'arguments')}")

                            # Tool call has type and arguments
                            if hasattr(item, 'arguments'):
                                # This is a tool call - extract the JSON arguments
                                response_text = item.arguments
                                context.logger.debug(f"Extracted arguments: {response_text[:100]}...")
                                break
                            elif hasattr(item, 'text'):
                                text_parts.append(item.text)
                            elif isinstance(item, dict):
                                if 'arguments' in item:
                                    response_text = item['arguments']
                                    break
                                elif 'text' in item:
                                    text_parts.append(item['text'])

                        # If no tool call found, join text parts
                        if response_text is None:
                            response_text = '\n'.join(text_parts) if text_parts else str(last_message.content)
                            context.logger.debug(f"No tool call found, using text parts or str(content)")
                    else:
                        # No content attribute - try to get string representation
                        context.logger.debug(f"No content attribute, using str(last_message)")
                        response_text = str(last_message)
                else:
                    response_text = str(response)
            else:
                # Chat completions format: response.choices[0].message.content
                response_text = response.choices[0].message.content

            # Strip markdown code fences if present
            cleaned_response = self._strip_markdown_fences(response_text)

            # Save response to file
            self._save_response(context, response)

            # Get usage info
            if api_endpoint == 'responses':
                # Responses API may have different usage structure
                usage = {
                    "prompt_tokens": getattr(response.usage, 'input_tokens', 0) if hasattr(response, 'usage') else 0,
                    "completion_tokens": getattr(response.usage, 'output_tokens', 0) if hasattr(response, 'usage') else 0,
                    "total_tokens": getattr(response.usage, 'total_tokens', 0) if hasattr(response, 'usage') else 0
                }

                # Extract cached token details if available (for prompt caching)
                if hasattr(response, 'usage') and hasattr(response.usage, 'input_tokens_details'):
                    details = response.usage.input_tokens_details
                    usage["cached_tokens"] = getattr(details, 'cached_tokens', 0)
                else:
                    usage["cached_tokens"] = 0
            else:
                # Chat completions format
                usage = {
                    "prompt_tokens": response.usage.prompt_tokens,
                    "completion_tokens": response.usage.completion_tokens,
                    "total_tokens": response.usage.total_tokens
                }

                # Extract cached token details if available (for prompt caching)
                if hasattr(response.usage, 'prompt_tokens_details'):
                    details = response.usage.prompt_tokens_details
                    usage["cached_tokens"] = getattr(details, 'cached_tokens', 0)
                else:
                    usage["cached_tokens"] = 0

            # Update total token usage
            OpenAICallModule.total_prompt_tokens += usage["prompt_tokens"]
            OpenAICallModule.total_completion_tokens += usage["completion_tokens"]
            OpenAICallModule.total_tokens += usage["total_tokens"]

            # Update status display with token usage
            context.logger.debug(f"About to update status display: model={model}")
            try:
                from engine.workflow_status import get_status_display
                context.logger.debug("Imported get_status_display")
                display = get_status_display()
                context.logger.debug(f"Got display instance: {display}")
                pt = usage["prompt_tokens"]
                ct = usage["completion_tokens"]
                tt = usage["total_tokens"]
                cached = usage.get("cached_tokens", 0)
                context.logger.debug(f"Calling display.add_tokens(prompt={pt}, completion={ct}, total={tt}, cached={cached}, model={model})")
                display.add_tokens(pt, ct, tt, model, cached)
                context.logger.debug("add_tokens call completed")
            except Exception as e:
                # Log error for debugging
                context.logger.debug(f"Failed to update status display with tokens: {e}")
                import traceback
                context.logger.debug(traceback.format_exc())

            context.logger.debug("=== OpenAI API Response ===")
            context.logger.debug(f"Response body: {cleaned_response[:500]}{'...' if len(cleaned_response) > 500 else ''}")
            context.logger.debug(f"Elapsed time: {elapsed:.1f}s")

            # Log token usage as info with totals
            cached_tokens = usage.get("cached_tokens", 0)
            context.logger.debug(f"Token usage - Prompt: {usage['prompt_tokens']}, "
                f"Completion: {usage['completion_tokens']}, "
                f"Total: {usage['total_tokens']}"
                f"{f', Cached: {cached_tokens}' if cached_tokens > 0 else ''}"
            )
            context.logger.debug(f"Total usage this session - Prompt: {OpenAICallModule.total_prompt_tokens}, "
                f"Completion: {OpenAICallModule.total_completion_tokens}, "
                f"Total: {OpenAICallModule.total_tokens}"
            )

            # Parse JSON response if output_schema was provided
            parsed_response = cleaned_response
            if output_schema:
                try:
                    parsed_response = json.loads(cleaned_response)
                except json.JSONDecodeError:
                    # If parsing fails, keep as string
                    context.logger.warning("Failed to parse JSON response, returning as string")
                    parsed_response = cleaned_response

            return {
                "response": parsed_response,
                "response_text": cleaned_response,  # Keep original string for retries
                "model": response.model,
                "usage": usage,
                "token_usage": usage["total_tokens"],  # Backwards compatibility
                "token_usage_detailed": {
                    "model_used": model,  # Use requested model name (normalized)
                    "prompt_tokens": usage["prompt_tokens"],
                    "completion_tokens": usage["completion_tokens"],
                    "total_tokens": usage["total_tokens"],
                    "cached_tokens": usage.get("cached_tokens", 0)
                }
            }

        except Exception as e:
            raise ModuleExecutionError(
                self.module_id,
                f"OpenAI API call failed: {str(e)}",
                e
            )

    def _load_caching_config(self, model: str, context) -> Dict[str, Any]:
        """
        Load prompt caching config from modular/config.json
        Selects appropriate config based on current model
        """
        import os

        # Path to global config file
        config_path = os.path.join(
            os.path.dirname(os.path.dirname(os.path.dirname(__file__))),
            'config.json'
        )

        # Load config file
        if not os.path.exists(config_path):
            context.logger.debug(f"Global config not found: {config_path}, caching disabled")
            return {'enabled': False, 'cache_system_message': False, 'cache_user_prefix': False}

        try:
            with open(config_path, 'r', encoding='utf-8') as f:
                global_config = json.load(f)
        except Exception as e:
            context.logger.warning(f"Failed to load global config: {e}, caching disabled")
            return {'enabled': False, 'cache_system_message': False, 'cache_user_prefix': False}

        # Get prompt_caching config section
        caching_config = global_config.get('prompt_caching', {})
        if not caching_config:
            context.logger.debug("No 'prompt_caching' section in config, caching disabled")
            return {'enabled': False, 'cache_system_message': False, 'cache_user_prefix': False}

        # Get model-specific config, fall back to default
        model_config = caching_config.get(model)
        if model_config:
            context.logger.debug(f"Using prompt caching config for model: {model}")
            return model_config
        else:
            default_config = caching_config.get('default', {
                'enabled': False,
                'cache_system_message': False,
                'cache_user_prefix': False
            })
            context.logger.debug(f"No caching config for model '{model}', using default")
            return default_config

    def _convert_messages_to_responses_input(self, messages: List[Dict[str, Any]], cache_system: bool = False, cache_first_user: bool = False) -> List[Dict[str, Any]]:
        """
        Convert chat completions messages format to responses API input format

        Chat completions format:
            {"role": "system|user|assistant", "content": "text" or [{"type": "text", ...}]}

        Responses API format:
            {"role": "developer|user|assistant", "content": [{"type": "input_text|output_text", "text": "..."}]}

        Note: User/developer messages use "input_text", assistant messages use "output_text"

        Args:
            messages: List of messages in chat completions format
            cache_system: Enable caching for system/developer message
            cache_first_user: Enable caching for first user message

        Returns:
            List of messages in responses API format
        """
        converted = []
        user_message_count = 0

        for msg in messages:
            role = msg["role"]
            content = msg["content"]

            # Map system -> developer
            if role == "system":
                role = "developer"

            # Determine content type based on role
            # Assistant messages use output_text, user/developer use input_text
            text_type = "output_text" if role == "assistant" else "input_text"
            image_type = "output_image" if role == "assistant" else "input_image"

            # Convert content to typed array format
            if isinstance(content, str):
                # Simple string content
                converted_content = [{"type": text_type, "text": content}]
            elif isinstance(content, list):
                # Already in array format (e.g., vision API with images)
                converted_content = []
                for item in content:
                    item_type = item.get("type")

                    if item_type == "text":
                        # Text content - strip cache_control (not supported in responses API)
                        text_item = {
                            "type": text_type,
                            "text": item.get("text", "")
                        }
                        converted_content.append(text_item)
                    elif item_type == "image_url":
                        # Image content - strip cache_control
                        image_url_data = item.get("image_url", {})
                        url = image_url_data.get("url", "") if isinstance(image_url_data, dict) else image_url_data

                        # For responses API, images use input_image or output_image with image_url format
                        converted_content.append({
                            "type": image_type,
                            "image_url": url
                        })
                    else:
                        # Unknown type, convert to text (strip any cache_control)
                        text = item.get("text", str(item))
                        converted_content.append({
                            "type": text_type,
                            "text": text
                        })
            else:
                # Unexpected format, wrap as text
                converted_content = [{"type": text_type, "text": str(content)}]

            converted.append({
                "role": role,
                "content": converted_content
            })

            # Track user messages for cache marking
            if role == "user":
                user_message_count += 1

        return converted

    def _strip_markdown_fences(self, text: str) -> str:
        """
        Strip markdown code fences from response

        Handles patterns like:
        - ```json\n{...}\n```
        - ```\n{...}\n```
        - Some text before\n```json\n{...}\n```
        """
        # Try to find JSON code block anywhere in the text
        pattern = r'```(?:json)?\s*\n([\s\S]*?)\n```'
        match = re.search(pattern, text, re.DOTALL)
        if match:
            return match.group(1).strip()

        # Fallback: check if entire text is wrapped in code fences
        pattern = r'^```(?:json)?[\s\S]*?\n(.*)\n```\s*$'
        match = re.match(pattern, text.strip(), re.DOTALL)
        if match:
            return match.group(1).strip()

        return text

    def _sanitize_for_logging(self, data):
        """Sanitize data for logging by shortening base64 image data"""
        import copy
        sanitized = copy.deepcopy(data)

        def _sanitize_recursive(obj):
            if isinstance(obj, dict):
                for key, value in obj.items():
                    if key == "url" and isinstance(value, str) and value.startswith("data:image/"):
                        # Shorten base64 data URLs
                        if "base64," in value:
                            prefix = value.split("base64,")[0] + "base64,"
                            obj[key] = prefix + value.split("base64,")[1][:10] + "...[truncated]"
                    elif isinstance(value, (dict, list)):
                        _sanitize_recursive(value)
            elif isinstance(obj, list):
                for item in obj:
                    if isinstance(item, (dict, list)):
                        _sanitize_recursive(item)

        _sanitize_recursive(sanitized)
        return sanitized

    def _save_content_to_file(self, call_dir: str, content: Any, prefix: str, index: int) -> dict:
        """
        Save content to file and return reference dict.

        Args:
            call_dir: Directory to save file in
            content: Content to save (string, dict, or list)
            prefix: File prefix (e.g., 'request_content', 'response_content')
            index: Content index number

        Returns:
            Dict with $ref and type keys
        """
        # Check if content is JSON
        is_json = False
        parsed_json = None

        if isinstance(content, str):
            try:
                parsed_json = json.loads(content)
                is_json = True
            except (json.JSONDecodeError, ValueError):
                is_json = False
        elif isinstance(content, (dict, list)):
            is_json = True
            parsed_json = content

        # Save based on content type
        if is_json:
            # Save as JSON with proper formatting
            filename = f'{prefix}_{index}.json'
            content_file = os.path.join(call_dir, filename)
            with open(content_file, 'w', encoding='utf-8') as f:
                json.dump(parsed_json, f, indent=2)

            return {
                "$ref": filename,
                "type": "json"
            }
        else:
            # Save as text
            filename = f'{prefix}_{index}.txt'
            content_file = os.path.join(call_dir, filename)
            with open(content_file, 'w', encoding='utf-8') as f:
                f.write(content)

            return {
                "$ref": filename,
                "type": "text"
            }

    def _extract_request_content_completions(self, messages: list, call_dir: str) -> int:
        """
        Extract content from /completions messages and save to files.
        Modifies messages in-place to replace content with refs.

        Returns:
            Number of content items extracted
        """
        content_index = 0

        for msg in messages:
            content = msg.get('content')

            if isinstance(content, str):
                # Simple string content
                msg['content'] = self._save_content_to_file(
                    call_dir, content, 'request_content', content_index
                )
                content_index += 1

            elif isinstance(content, list):
                # Multipart content - extract text parts only
                for part in content:
                    if isinstance(part, dict) and part.get('type') == 'text':
                        text_content = part.get('text', '')
                        part['text'] = self._save_content_to_file(
                            call_dir, text_content, 'request_content', content_index
                        )
                        content_index += 1

        return content_index

    def _extract_request_content_responses(self, input_messages: list, call_dir: str) -> int:
        """
        Extract content from /responses input and save to files.
        Modifies input_messages in-place to replace content with refs.

        Returns:
            Number of content items extracted
        """
        content_index = 0

        for msg in input_messages:
            content = msg.get('content', [])
            for part in content:
                if isinstance(part, dict) and part.get('type') in ['input_text', 'output_text']:
                    text_content = part.get('text', '')
                    part['text'] = self._save_content_to_file(
                        call_dir, text_content, 'request_content', content_index
                    )
                    content_index += 1

        return content_index

    def _extract_response_content(self, output_list: list, call_dir: str) -> int:
        """
        Extract content from /responses output and save to files.
        Modifies output_list in-place to replace content with refs.

        Returns:
            Number of content items extracted
        """
        content_index = 0

        if output_list and isinstance(output_list, list):
            # Get the last output message
            last_output = output_list[-1]
            if 'content' in last_output and isinstance(last_output['content'], list):
                # Process each content item
                for content_item in last_output['content']:
                    if isinstance(content_item, dict) and 'text' in content_item:
                        text_content = content_item['text']
                        content_item['text'] = self._save_content_to_file(
                            call_dir, text_content, 'response_content', content_index
                        )
                        content_index += 1

        return content_index

    def _save_request(self, context, api_endpoint: str, model: str, temperature, max_tokens,
                      request_params: Dict[str, Any], output_schema, metadata: Dict[str, Any]):
        """Save API request to file"""
        try:
            # Get project folder (must exist - no fallback)
            project_folder = context.services['project_folder']

            # Extract step_id from metadata
            step_id = metadata.get('step_id', 'unknown') if metadata else 'unknown'

            # Create timestamped directory
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S_%f")
            call_dir_name = f"{step_id}_call_{timestamp}"
            call_dir = os.path.join(project_folder, 'ws', 'api_calls', call_dir_name)
            os.makedirs(call_dir, exist_ok=True)

            # Store for _save_response() to use
            self._current_call_dir = call_dir
            self._current_api_endpoint = api_endpoint

            # Make a copy of request_params to modify
            import copy
            request_dict = copy.deepcopy(request_params)

            # Extract content to separate files based on endpoint
            if api_endpoint == 'completions':
                messages = request_dict.get('messages', [])
                self._extract_request_content_completions(messages, call_dir)
            else:  # responses
                input_messages = request_dict.get('input', [])
                self._extract_request_content_responses(input_messages, call_dir)

            # Write request.json
            request_file = os.path.join(call_dir, 'request.json')
            with open(request_file, 'w', encoding='utf-8') as f:
                json.dump(request_dict, f, indent=2)

            # Save schema.json if applicable (only for /responses with output_schema)
            if api_endpoint == 'responses' and output_schema:
                schema_file = os.path.join(call_dir, 'schema.json')
                with open(schema_file, 'w', encoding='utf-8') as f:
                    json.dump(output_schema, f, indent=2)

            context.logger.debug(f"Saved API request to {call_dir}")

        except KeyError as e:
            context.logger.debug(f"Failed to save API request - missing required service: {e}")
            raise
        except Exception as e:
            context.logger.debug(f"Failed to save API request: {e}")

    def _save_response(self, context, response):
        """Save API response to file"""
        try:
            # Use the same directory that was created in _save_request()
            if not hasattr(self, '_current_call_dir'):
                context.logger.debug("Cannot save response - no call directory set")
                return

            call_dir = self._current_call_dir
            api_endpoint = getattr(self, '_current_api_endpoint', 'completions')

            # Convert response to dict
            try:
                response_dict = response.model_dump()  # Pydantic v2
            except AttributeError:
                try:
                    response_dict = response.dict()  # Pydantic v1
                except AttributeError:
                    # Fallback to converting to dict manually
                    response_dict = {"error": "Could not serialize response object"}

            # For /responses endpoint, extract content to separate files
            if api_endpoint == 'responses' and 'output' in response_dict:
                output_list = response_dict['output']
                self._extract_response_content(output_list, call_dir)

            # Write response.json
            response_file = os.path.join(call_dir, 'response.json')
            with open(response_file, 'w', encoding='utf-8') as f:
                json.dump(response_dict, f, indent=2)

            context.logger.debug(f"Saved API response to {call_dir}")

        except Exception as e:
            context.logger.debug(f"Failed to save API response: {e}")

    def _encode_image(self, image_path: str, context) -> str:
        """Encode image file to base64 string"""
        try:
            context.logger.debug(f"Reading image file: {image_path}")
            with open(image_path, "rb") as image_file:
                return base64.b64encode(image_file.read()).decode('utf-8')
        except FileNotFoundError:
            raise ModuleExecutionError(
                self.module_id,
                f"Image file not found: {image_path}\nMake sure the image is in the project folder.",
                None
            )
        except Exception as e:
            raise ModuleExecutionError(
                self.module_id,
                f"Failed to encode image: {str(e)}",
                e
            )

    def _build_message_content(self, data, context, label: str = "message") -> Any:
        """
        Build message content from various input formats.

        Supports:
        - String: Returns as-is
        - Dict: Extracts content field, preserves cache_ttl
        - Array: Keeps items separate for proper caching, supporting type: text, state, image

        For array format, returns multipart content array to enable OpenAI prompt caching
        on individual segments.

        Args:
            data: Input data (string, dict, or array)
            context: Execution context
            label: Label for debug logging (e.g., "system", "user")

        Returns:
            String for simple content, or list for multipart content (for caching/images)
        """
        # Simple string - return as-is
        if isinstance(data, str):
            return data

        # Single dict (already resolved by parameter resolver)
        if isinstance(data, dict):
            content = data.get('content', str(data))
            return str(content) if isinstance(content, str) else content

        # Array of items - keep separate for caching
        if isinstance(data, list):
            content_parts = []

            for item in data:
                if isinstance(item, str):
                    # Plain string - add as text part
                    content_parts.append({"type": "text", "text": item})

                elif isinstance(item, dict):
                    item_type = item.get('type', 'text')

                    if item_type == 'image':
                        # Image type - encode and add
                        image_path = item.get('content', '')
                        if image_path:
                            # Resolve relative path
                            if not os.path.isabs(image_path):
                                project_folder = context.services.get('project_folder', '.')
                                resolved_path = os.path.join(project_folder, image_path)
                                context.logger.debug(f"Resolved {label} image path: {resolved_path}")
                            else:
                                resolved_path = image_path

                            # Encode image
                            image_data = self._encode_image(resolved_path, context)
                            image_part = {
                                "type": "image_url",
                                "image_url": {
                                    "url": f"data:image/jpeg;base64,{image_data}"
                                }
                            }
                            content_parts.append(image_part)
                            context.logger.debug(f"Added {label} image from: {image_path}")

                    elif item_type in ('text', 'state', 'json'):
                        # Text/state/json type - get the content
                        content = item.get('content', '')
                        if content:
                            content_parts.append({"type": "text", "text": str(content)})
                    else:
                        # Unknown type, try to extract content
                        content = item.get('content', str(item))
                        content_parts.append({"type": "text", "text": str(content)})
                else:
                    # Unknown format, convert to string
                    content_parts.append({"type": "text", "text": str(item)})

            # Return array if we have multiple parts or images
            if len(content_parts) > 1 or any(p.get('type') == 'image_url' for p in content_parts):
                return content_parts

            # Single text-only part without caching - return as simple string
            if len(content_parts) == 1 and content_parts[0].get('type') == 'text':
                return content_parts[0]['text']

            return content_parts

        # Fallback
        return str(data)
