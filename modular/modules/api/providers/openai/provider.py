"""
OpenAI Provider - Self-contained OpenAI API implementation

This provider handles all OpenAI-specific logic:
- Message format conversion
- Image encoding and formatting
- API endpoint selection (responses vs completions)
- Token usage extraction
- Prompt caching
"""

import os
import sys
import json
import re
import time
import threading
import base64
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional

from ...base import LLMProviderBase, Message, MessageContent, ContentType
from ...registry import register


@register("openai")
class OpenAIProvider(LLMProviderBase):
    """
    OpenAI API provider implementation.

    Supports:
    - GPT-4, GPT-4o, GPT-4.1 models (chat completions)
    - O1, O3 reasoning models (responses API)
    - GPT-5 models (responses API with caching)
    - Vision (images in messages)
    - Structured output (JSON schemas)
    - Prompt caching (for supported models)
    """

    # Class variable to track total token usage across all calls
    total_prompt_tokens = 0
    total_completion_tokens = 0
    total_tokens = 0

    def __init__(self):
        """Initialize provider and load model capabilities."""
        self._models = self._load_models_config()

    def _load_models_config(self) -> Dict[str, Any]:
        """Load models.json from same directory as this file."""
        models_path = Path(__file__).parent / "models.json"
        try:
            with open(models_path, 'r', encoding='utf-8') as f:
                return json.load(f)
        except Exception as e:
            # Return minimal default if config not found
            return {
                "default": {
                    "api_endpoint": "responses",
                    "supports": {
                        "temperature": {"min": 0, "max": 2, "default": 1},
                        "max_tokens": {"max": 16384},
                        "vision": True,
                        "structured_output": True
                    }
                }
            }

    @property
    def provider_id(self) -> str:
        return "openai"

    def get_model_capabilities(self, model: str) -> Dict[str, Any]:
        """Get capabilities for a specific model."""
        # Try exact match first
        if model in self._models:
            return self._models[model]

        # Try prefix matching (e.g., "gpt-4o-2024-11-20" matches "gpt-4o")
        for model_key in self._models:
            if model.startswith(model_key):
                return self._models[model_key]

        # Fall back to default
        return self._models.get("default", {})

    def call(
        self,
        model: str,
        messages: List[Message],
        context: Any,
        **kwargs
    ) -> Dict[str, Any]:
        """
        Make an API call to OpenAI.

        Args:
            model: Model identifier (e.g., "gpt-4o", "o3")
            messages: List of Message objects
            context: Execution context
            **kwargs: Additional parameters (temperature, max_tokens, output_schema, etc.)

        Returns:
            Dict with content, usage, and raw_response
        """
        try:
            from openai import OpenAI
        except ImportError:
            raise RuntimeError(
                "openai library not installed. Install with: pip install openai"
            )

        # Get capabilities and validate kwargs
        capabilities = self.get_model_capabilities(model)
        validated_kwargs = self.validate_kwargs(kwargs, capabilities, context)
        supports = capabilities.get("supports", {})

        # Check if messages contain images and validate vision support
        has_images = self._messages_contain_images(messages)
        if has_images and not supports.get("vision", False):
            raise RuntimeError(
                f"Model '{model}' does not support vision/image inputs. "
                f"Use a vision-capable model like gpt-4o, gpt-4.1, o3, o4-mini, or gpt-5.1."
            )

        # Get API key
        api_key = validated_kwargs.pop('api_key', None) or os.getenv('OPENAI_API_KEY')
        if not api_key:
            raise RuntimeError(
                "OpenAI API key not provided and OPENAI_API_KEY env var not set"
            )

        # Initialize client
        client = OpenAI(api_key=api_key)

        # Convert messages to OpenAI format
        api_messages = self._convert_messages(messages, context)

        # Determine API endpoint - allow override from kwargs (ai_config)
        api_endpoint = validated_kwargs.pop('api_endpoint', None) or capabilities.get("api_endpoint", "responses")
        supports = capabilities.get("supports", {})

        # Extract output_schema for structured output
        output_schema = validated_kwargs.pop('output_schema', None)
        metadata = validated_kwargs.pop('metadata', None)

        # Extract caching options
        cache_system_message = validated_kwargs.pop('cache_system_message', False)
        cache_user_prefix = validated_kwargs.pop('cache_user_prefix', False)

        # Build request parameters
        if api_endpoint == "responses":
            request_params = self._build_responses_request(
                model, api_messages, validated_kwargs, output_schema, supports,
                cache_system_message, cache_user_prefix, context
            )
        else:
            request_params = self._build_completions_request(
                model, api_messages, validated_kwargs, output_schema, supports, context
            )

        # Log full request body (sanitized for base64)
        sanitized_params = self._sanitize_for_logging(request_params)
        context.logger.info(f"[AI REQUEST] OpenAI {api_endpoint} - model={model}")
        context.logger.info(f"[AI REQUEST BODY]\n{json.dumps(sanitized_params, indent=2)}")

        # Save request to file
        self._save_request(context, api_endpoint, model, request_params, output_schema, metadata)

        # Start timer display
        start_time = time.time()
        timer_running = threading.Event()
        timer_running.set()

        def show_timer():
            while timer_running.is_set():
                elapsed = time.time() - start_time
                if context.router:
                    context.router.update_temp_status(f"Calling OpenAI API ({model})... {elapsed:.1f}s")
                time.sleep(0.1)

        timer_thread = threading.Thread(target=show_timer, daemon=True)
        timer_thread.start()

        try:
            # Make API call
            if api_endpoint == "responses":
                response = client.responses.create(**request_params)
            else:
                response = client.chat.completions.create(**request_params)
        except KeyboardInterrupt:
            raise
        finally:
            timer_running.clear()
            timer_thread.join(timeout=0.5)
            if context.router:
                context.router.clear_temp_status()

        elapsed = time.time() - start_time

        # Extract response content
        if api_endpoint == "responses":
            content = self._extract_responses_content(response, context)
            usage = self._extract_responses_usage(response)
        else:
            content = self._extract_completions_content(response)
            usage = self._extract_completions_usage(response)

        # Strip markdown fences if present
        content = self._strip_markdown_fences(content)

        # Save response
        self._save_response(context, response)

        # Update totals
        OpenAIProvider.total_prompt_tokens += usage.get("prompt_tokens", 0)
        OpenAIProvider.total_completion_tokens += usage.get("completion_tokens", 0)
        OpenAIProvider.total_tokens += usage.get("total_tokens", 0)

        # Update status display
        self._update_status_display(model, usage, context)

        # Log full response body
        cached_tokens = usage.get("cached_tokens", 0)
        context.logger.info(f"[AI RESPONSE] OpenAI - elapsed={elapsed:.1f}s, tokens={usage['total_tokens']} (prompt={usage['prompt_tokens']}, completion={usage['completion_tokens']}, cached={cached_tokens})")
        context.logger.info(f"[AI RESPONSE BODY]\n{content}")

        # Parse JSON if schema was provided
        parsed_content = content
        if output_schema:
            try:
                parsed_content = json.loads(content)
            except json.JSONDecodeError:
                context.logger.warning("Failed to parse JSON response, returning as string")

        return {
            "content": parsed_content,
            "content_text": content,  # Always keep original string
            "usage": usage,
            "model": getattr(response, 'model', model),
            "raw_response": response
        }

    def _convert_messages(self, messages: List[Message], context) -> List[Dict]:
        """Convert Message objects to OpenAI API format."""
        result = []

        for msg in messages:
            # Check if single text content - can use simple format
            if len(msg.content) == 1 and msg.content[0].type == ContentType.TEXT:
                result.append({
                    "role": msg.role,
                    "content": msg.content[0].value
                })
            else:
                # Multimodal content - use array format
                content_parts = []
                for part in msg.content:
                    if part.type == ContentType.TEXT:
                        content_parts.append({
                            "type": "text",
                            "text": part.value
                        })
                    elif part.type == ContentType.IMAGE_PATH:
                        # Encode local image
                        image_data = self._encode_image(part.value, context)
                        content_parts.append({
                            "type": "image_url",
                            "image_url": {
                                "url": f"data:image/jpeg;base64,{image_data}",
                                "detail": part.detail or "auto"
                            }
                        })
                    elif part.type == ContentType.IMAGE_URL:
                        content_parts.append({
                            "type": "image_url",
                            "image_url": {
                                "url": part.value,
                                "detail": part.detail or "auto"
                            }
                        })
                    elif part.type == ContentType.IMAGE_BASE64:
                        content_parts.append({
                            "type": "image_url",
                            "image_url": {
                                "url": f"data:image/jpeg;base64,{part.value}",
                                "detail": part.detail or "auto"
                            }
                        })

                result.append({
                    "role": msg.role,
                    "content": content_parts
                })

        return result

    def _build_responses_request(
        self,
        model: str,
        messages: List[Dict],
        kwargs: Dict,
        output_schema: Optional[Dict],
        supports: Dict,
        cache_system_message: bool,
        cache_user_prefix: bool,
        context
    ) -> Dict:
        """Build request for /responses API endpoint."""
        # Convert messages to responses API format
        converted_input = self._convert_to_responses_format(messages)

        request = {
            "model": model,
            "input": converted_input
        }

        # Add max_tokens
        if "max_tokens" in kwargs:
            request["max_completion_tokens"] = int(kwargs["max_tokens"])

        # Add reasoning_effort if supported
        if "reasoning_effort" in kwargs and supports.get("reasoning_effort"):
            request["reasoning_effort"] = kwargs["reasoning_effort"]

        # Add temperature if supported
        if "temperature" in kwargs and supports.get("temperature") is not False:
            request["temperature"] = kwargs["temperature"]

        # Add prompt caching if requested
        if cache_system_message or cache_user_prefix:
            request["prompt_cache_retention"] = "24h"
            context.logger.debug(
                f"Prompt caching enabled: system={cache_system_message}, user_prefix={cache_user_prefix}"
            )

        # Handle structured output via text.format
        if output_schema:
            request["text"] = {
                "format": {
                    "type": "json_schema",
                    "name": "output_schema",
                    "schema": output_schema,
                    "strict": True
                }
            }
            context.logger.debug("Using strict JSON schema enforcement via text.format")

        return request

    def _build_completions_request(
        self,
        model: str,
        messages: List[Dict],
        kwargs: Dict,
        output_schema: Optional[Dict],
        supports: Dict,
        context
    ) -> Dict:
        """Build request for /chat/completions API endpoint."""
        request = {
            "model": model,
            "messages": messages
        }

        # Add temperature if supported
        if "temperature" in kwargs and supports.get("temperature") is not False:
            request["temperature"] = kwargs["temperature"]

        # Add max_tokens
        if "max_tokens" in kwargs:
            request["max_tokens"] = int(kwargs["max_tokens"])

        # Handle output schema - add to prompt and enable JSON mode
        if output_schema:
            # Find last user message and append schema
            for i in range(len(messages) - 1, -1, -1):
                if messages[i].get("role") == "user":
                    schema_text = f"\n\nPlease respond with JSON matching this schema:\n```json\n{json.dumps(output_schema, indent=2)}\n```"
                    content = messages[i]["content"]
                    if isinstance(content, str):
                        messages[i]["content"] = content + schema_text
                    elif isinstance(content, list):
                        for item in content:
                            if item.get("type") == "text":
                                item["text"] = item["text"] + schema_text
                                break
                    break
            request["response_format"] = {"type": "json_object"}

        return request

    def _convert_to_responses_format(self, messages: List[Dict]) -> List[Dict]:
        """Convert chat completions format to responses API format."""
        converted = []

        for msg in messages:
            role = msg["role"]
            content = msg["content"]

            # Map system -> developer
            if role == "system":
                role = "developer"

            # Determine content type based on role
            text_type = "output_text" if role == "assistant" else "input_text"
            image_type = "output_image" if role == "assistant" else "input_image"

            # Convert content
            if isinstance(content, str):
                converted_content = [{"type": text_type, "text": content}]
            elif isinstance(content, list):
                converted_content = []
                for item in content:
                    item_type = item.get("type")
                    if item_type == "text":
                        converted_content.append({
                            "type": text_type,
                            "text": item.get("text", "")
                        })
                    elif item_type == "image_url":
                        image_url_data = item.get("image_url", {})
                        url = image_url_data.get("url", "") if isinstance(image_url_data, dict) else image_url_data
                        converted_content.append({
                            "type": image_type,
                            "image_url": url
                        })
            else:
                converted_content = [{"type": text_type, "text": str(content)}]

            converted.append({
                "role": role,
                "content": converted_content
            })

        return converted

    def _extract_responses_content(self, response, context) -> str:
        """Extract text content from responses API response."""
        if hasattr(response, 'output') and response.output:
            last_message = response.output[-1] if isinstance(response.output, list) else response.output

            # Check for tool call (function response)
            if hasattr(last_message, 'arguments') and last_message.arguments and last_message.arguments != '{}':
                return last_message.arguments

            if hasattr(last_message, 'content'):
                content_items = last_message.content if isinstance(last_message.content, list) else [last_message.content]

                text_parts = []
                for item in content_items:
                    if hasattr(item, 'arguments') and item.arguments:
                        return item.arguments
                    elif hasattr(item, 'text'):
                        text_parts.append(item.text)
                    elif isinstance(item, dict):
                        if 'arguments' in item:
                            return item['arguments']
                        elif 'text' in item:
                            text_parts.append(item['text'])

                if text_parts:
                    return '\n'.join(text_parts)

            return str(last_message)

        return str(response)

    def _extract_completions_content(self, response) -> str:
        """Extract text content from completions API response."""
        return response.choices[0].message.content

    def _extract_responses_usage(self, response) -> Dict:
        """Extract usage info from responses API response."""
        usage = {
            "prompt_tokens": getattr(response.usage, 'input_tokens', 0) if hasattr(response, 'usage') else 0,
            "completion_tokens": getattr(response.usage, 'output_tokens', 0) if hasattr(response, 'usage') else 0,
            "total_tokens": getattr(response.usage, 'total_tokens', 0) if hasattr(response, 'usage') else 0,
            "cached_tokens": 0
        }

        if hasattr(response, 'usage') and hasattr(response.usage, 'input_tokens_details'):
            details = response.usage.input_tokens_details
            usage["cached_tokens"] = getattr(details, 'cached_tokens', 0)

        return usage

    def _extract_completions_usage(self, response) -> Dict:
        """Extract usage info from completions API response."""
        usage = {
            "prompt_tokens": response.usage.prompt_tokens,
            "completion_tokens": response.usage.completion_tokens,
            "total_tokens": response.usage.total_tokens,
            "cached_tokens": 0
        }

        if hasattr(response.usage, 'prompt_tokens_details'):
            details = response.usage.prompt_tokens_details
            usage["cached_tokens"] = getattr(details, 'cached_tokens', 0)

        return usage

    def _encode_image(self, image_path: str, context) -> str:
        """Encode local image file to base64."""
        # Resolve relative path
        if not os.path.isabs(image_path):
            project_folder = context.services.get('project_folder', '.')
            image_path = os.path.join(project_folder, image_path)

        try:
            with open(image_path, "rb") as f:
                return base64.b64encode(f.read()).decode('utf-8')
        except FileNotFoundError:
            raise RuntimeError(f"Image file not found: {image_path}")
        except Exception as e:
            raise RuntimeError(f"Failed to encode image: {str(e)}")

    def _messages_contain_images(self, messages: List[Message]) -> bool:
        """Check if any message contains image content."""
        for msg in messages:
            for content in msg.content:
                if content.type in (ContentType.IMAGE_PATH, ContentType.IMAGE_URL, ContentType.IMAGE_BASE64):
                    return True
        return False

    def _strip_markdown_fences(self, text: str) -> str:
        """Strip markdown code fences from response."""
        pattern = r'```(?:json)?\s*\n([\s\S]*?)\n```'
        match = re.search(pattern, text, re.DOTALL)
        if match:
            return match.group(1).strip()
        return text

    def _sanitize_for_logging(self, data: Dict) -> Dict:
        """Sanitize data for logging by shortening base64 images."""
        import copy
        sanitized = copy.deepcopy(data)

        def _sanitize_recursive(obj):
            if isinstance(obj, dict):
                for key, value in obj.items():
                    if key == "url" and isinstance(value, str) and value.startswith("data:image/"):
                        if "base64," in value:
                            prefix = value.split("base64,")[0] + "base64,"
                            obj[key] = prefix + "...[truncated]"
                    elif key == "image_url" and isinstance(value, str) and value.startswith("data:image/"):
                        if "base64," in value:
                            prefix = value.split("base64,")[0] + "base64,"
                            obj[key] = prefix + "...[truncated]"
                    elif isinstance(value, (dict, list)):
                        _sanitize_recursive(value)
            elif isinstance(obj, list):
                for item in obj:
                    if isinstance(item, (dict, list)):
                        _sanitize_recursive(item)

        _sanitize_recursive(sanitized)
        return sanitized

    def _update_status_display(self, model: str, usage: Dict, context):
        """Update the status display with token usage."""
        try:
            from engine.workflow_status import get_status_display
            display = get_status_display()
            display.add_tokens(
                usage["prompt_tokens"],
                usage["completion_tokens"],
                usage["total_tokens"],
                model,
                usage.get("cached_tokens", 0)
            )
        except Exception as e:
            context.logger.debug(f"Failed to update status display: {e}")

    def _save_request(self, context, api_endpoint: str, model: str,
                      request_params: Dict, output_schema: Optional[Dict], metadata: Optional[Dict]):
        """Save API request to file for debugging."""
        try:
            project_folder = context.services.get('project_folder')
            if not project_folder:
                return

            step_id = metadata.get('step_id', 'unknown') if metadata else 'unknown'
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S_%f")
            call_dir_name = f"{step_id}_call_{timestamp}"
            call_dir = os.path.join(project_folder, 'ws', 'api_calls', call_dir_name)
            os.makedirs(call_dir, exist_ok=True)

            # Store for _save_response
            self._current_call_dir = call_dir
            self._current_api_endpoint = api_endpoint

            # Write request
            request_file = os.path.join(call_dir, 'request.json')
            with open(request_file, 'w', encoding='utf-8') as f:
                json.dump(self._sanitize_for_logging(request_params), f, indent=2)

            if output_schema:
                schema_file = os.path.join(call_dir, 'schema.json')
                with open(schema_file, 'w', encoding='utf-8') as f:
                    json.dump(output_schema, f, indent=2)

        except Exception as e:
            context.logger.debug(f"Failed to save API request: {e}")

    def _save_response(self, context, response):
        """Save API response to file for debugging."""
        try:
            if not hasattr(self, '_current_call_dir'):
                return

            call_dir = self._current_call_dir

            # Convert response to dict
            try:
                response_dict = response.model_dump()
            except AttributeError:
                try:
                    response_dict = response.dict()
                except AttributeError:
                    response_dict = {"error": "Could not serialize response"}

            response_file = os.path.join(call_dir, 'response.json')
            with open(response_file, 'w', encoding='utf-8') as f:
                json.dump(response_dict, f, indent=2, default=str)

        except Exception as e:
            context.logger.debug(f"Failed to save API response: {e}")
