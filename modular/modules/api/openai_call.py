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
                name="prompt",
                type="string",
                required=False,
                default=None,
                description="The prompt text (use this OR messages, not both)"
            ),
            ModuleInput(
                name="messages",
                type="array",
                required=False,
                default=None,
                description="Conversation messages array (use this OR prompt, not both)"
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
            prompt = self.get_input_value(inputs, 'prompt')
            messages = self.get_input_value(inputs, 'messages')
            system = self.get_input_value(inputs, 'system')
            api_key = self.get_input_value(inputs, 'api_key')
            image_path = self.get_input_value(inputs, 'image_path')
            image_url = self.get_input_value(inputs, 'image_url')
            output_schema = self.get_input_value(inputs, 'output_schema')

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

            # Get API endpoint from config (defaults to 'completions')
            api_endpoint = merged_config.get('api_endpoint', 'completions')

            # Force completions endpoint when image is provided (responses doesn't support images)
            if (image_path or image_url) and api_endpoint == 'responses':
                context.logger.debug(f"Forcing completions endpoint due to image input (was: {api_endpoint})")
                api_endpoint = 'completions'

            # Validate inputs
            if not prompt and not messages:
                raise ModuleExecutionError(
                    self.module_id,
                    "Either 'prompt' or 'messages' must be provided",
                    None
                )

            if prompt and messages:
                raise ModuleExecutionError(
                    self.module_id,
                    "Cannot provide both 'prompt' and 'messages' - use one or the other",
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

            client = OpenAI(api_key=api_key)

            # Build messages array
            if messages:
                # Use provided messages array
                api_messages = messages.copy() if isinstance(messages, list) else [messages]

                # If image is provided, inject it into the first user message
                if image_path or image_url:
                    # Find first user message and convert content to multipart format
                    for i, msg in enumerate(api_messages):
                        if msg.get('role') == 'user':
                            current_content = msg.get('content', '')

                            # Build multipart content array
                            content_parts = []

                            # Add text content
                            if isinstance(current_content, str):
                                content_parts.append({"type": "text", "text": current_content})
                            elif isinstance(current_content, list):
                                # Already multipart, keep existing parts
                                content_parts.extend(current_content)

                            # Add image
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

                            # Update message with multipart content
                            api_messages[i]['content'] = content_parts
                            break  # Only add to first user message
            else:
                # Build from prompt and optional system message
                api_messages = []
                if system and not model.startswith('o1'):
                    # Add system message (not supported in o1 models)
                    api_messages.append({"role": "system", "content": system})

                # Build user message content (may include image)
                if image_path or image_url:
                    # Vision API format with image
                    content = [{"type": "text", "text": prompt}]

                    if image_path:
                        # If relative path, resolve against project folder
                        # If absolute path, use as-is
                        if not os.path.isabs(image_path):
                            project_folder = context.services.get('project_folder', '.')
                            image_path = os.path.join(project_folder, image_path)
                            context.logger.debug(f"Resolved image path: {image_path}")

                        # Encode local image file
                        image_data = self._encode_image(image_path, context)
                        content.append({
                            "type": "image_url",
                            "image_url": {
                                "url": f"data:image/jpeg;base64,{image_data}"
                            }
                        })
                    elif image_url:
                        # Use image URL directly
                        content.append({
                            "type": "image_url",
                            "image_url": {"url": image_url}
                        })

                    api_messages.append({"role": "user", "content": content})
                else:
                    # Standard text-only message
                    api_messages.append({"role": "user", "content": prompt})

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
                converted_input = self._convert_messages_to_responses_input(api_messages)

                request_params = {
                    "model": model,
                    "input": converted_input
                }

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
                if api_endpoint == 'responses':
                    response = client.responses.create(**request_params)
                else:
                    response = client.chat.completions.create(**request_params)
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

            # Get usage info
            if api_endpoint == 'responses':
                # Responses API may have different usage structure
                usage = {
                    "prompt_tokens": getattr(response.usage, 'input_tokens', 0) if hasattr(response, 'usage') else 0,
                    "completion_tokens": getattr(response.usage, 'output_tokens', 0) if hasattr(response, 'usage') else 0,
                    "total_tokens": getattr(response.usage, 'total_tokens', 0) if hasattr(response, 'usage') else 0
                }
            else:
                # Chat completions format
                usage = {
                    "prompt_tokens": response.usage.prompt_tokens,
                    "completion_tokens": response.usage.completion_tokens,
                    "total_tokens": response.usage.total_tokens
                }

            # Update total token usage
            OpenAICallModule.total_prompt_tokens += usage["prompt_tokens"]
            OpenAICallModule.total_completion_tokens += usage["completion_tokens"]
            OpenAICallModule.total_tokens += usage["total_tokens"]

            # Update status display with token usage
            try:
                from engine.status_display import get_status_display
                display = get_status_display()
                display.add_tokens(usage["prompt_tokens"], usage["completion_tokens"], usage["total_tokens"])
            except Exception:
                # Silently fail if status display is not available
                pass

            context.logger.debug("=== OpenAI API Response ===")
            context.logger.debug(f"Response body: {cleaned_response[:500]}{'...' if len(cleaned_response) > 500 else ''}")
            context.logger.debug(f"Elapsed time: {elapsed:.1f}s")

            # Log token usage as info with totals
            context.logger.info(
                f"Token usage - Prompt: {usage['prompt_tokens']}, "
                f"Completion: {usage['completion_tokens']}, "
                f"Total: {usage['total_tokens']}"
            )
            context.logger.info(
                f"Total usage this session - Prompt: {OpenAICallModule.total_prompt_tokens}, "
                f"Completion: {OpenAICallModule.total_completion_tokens}, "
                f"Total: {OpenAICallModule.total_tokens}"
            )

            return {
                "response": cleaned_response,
                "model": response.model,
                "usage": usage
            }

        except Exception as e:
            raise ModuleExecutionError(
                self.module_id,
                f"OpenAI API call failed: {str(e)}",
                e
            )

    def _convert_messages_to_responses_input(self, messages: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """
        Convert chat completions messages format to responses API input format

        Chat completions format:
            {"role": "system|user|assistant", "content": "text" or [{"type": "text", ...}]}

        Responses API format:
            {"role": "developer|user|assistant", "content": [{"type": "input_text|output_text", "text": "..."}]}

        Note: User/developer messages use "input_text", assistant messages use "output_text"

        Args:
            messages: List of messages in chat completions format

        Returns:
            List of messages in responses API format
        """
        converted = []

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
                        # Text content
                        converted_content.append({
                            "type": text_type,
                            "text": item.get("text", "")
                        })
                    elif item_type == "image_url":
                        # Image content
                        image_url_data = item.get("image_url", {})
                        url = image_url_data.get("url", "") if isinstance(image_url_data, dict) else image_url_data

                        # For responses API, images use input_image or output_image
                        converted_content.append({
                            "type": image_type,
                            "source": {"type": "url", "url": url}
                        })
                    else:
                        # Unknown type, preserve as-is
                        converted_content.append(item)
            else:
                # Unexpected format, wrap as text
                converted_content = [{"type": text_type, "text": str(content)}]

            converted.append({
                "role": role,
                "content": converted_content
            })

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
