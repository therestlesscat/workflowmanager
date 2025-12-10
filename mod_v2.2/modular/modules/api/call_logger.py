"""
API Call Logger - Handles saving API requests and responses to filesystem
"""

import os
import json
import copy
from datetime import datetime
from typing import Dict, Any, Optional, List, Tuple


# Provider-specific extraction rules for nice file naming
# Format: (json_path_pattern, file_prefix)
EXTRACTION_RULES = {
    "openai": {
        "request": [
            # Chat Completions API: messages[i].content (when string)
            ("messages[].content", "message_{i}_content"),
            # Chat Completions API: messages[i].content[j].text (when array of content blocks)
            ("messages[].content[].text", "message_{i}_content_{j}"),
            # Responses API: input[i].content (when string)
            ("input[].content", "input_{i}_content"),
            # Responses API: input[i].content[j].text (when array of content blocks)
            ("input[].content[].text", "input_{i}_content_{j}"),
        ],
        "response": [
            # Chat Completions API: choices[i].message.content
            ("choices[].message.content", "response_{i}"),
            # Responses API: output[i].content[j].text
            ("output[].content[].text", "output_{i}_content_{j}"),
            # Responses API: output.content[i].text (single output object)
            ("output.content[].text", "output_content_{i}"),
        ]
    },
    "anthropic": {
        "request": [
            # system (when string)
            ("system", "system"),
            # system[i].text (when array)
            ("system[].text", "system_{i}"),
            # messages[i].content (when string)
            ("messages[].content", "message_{i}_content"),
            # messages[i].content[j].text (when array)
            ("messages[].content[].text", "message_{i}_content_{j}"),
        ],
        "response": [
            # content[i].text
            ("content[].text", "response_content_{i}"),
        ]
    }
}



class APICallLogger:
    """
    Handles logging of API requests and responses to the filesystem.

    This class provides a centralized way to save API call data for debugging,
    auditing, and analysis. It can be customized via subclassing or configuration.

    Features:
    - Extracts large text content to separate .txt/.json files
    - Provider-aware extraction with nice file naming
    - Base64 image truncation for readable logs

    Usage:
        logger = APICallLogger()
        logger.save_request(context, step_id, provider, model, request_params, schema, metadata)
        # ... make API call ...
        logger.save_response(context, response)
    """

    def __init__(self, config: Optional[Dict[str, Any]] = None):
        """
        Initialize the API call logger.

        Args:
            config: Optional configuration dict with settings like:
                - enabled: bool - Whether logging is enabled (default: True)
                - base_folder: str - Subfolder name within ws/ (default: 'api_calls')
                - save_schema: bool - Whether to save output schema (default: True)
                - truncate_base64: bool - Whether to truncate base64 images (default: True)
                - extract_content: bool - Whether to extract large content to files (default: True)
        """
        self.config = config or {}
        self._current_call_dir: Optional[str] = None
        self._current_provider: Optional[str] = None
        self._current_metadata: Dict[str, Any] = {}

    @property
    def enabled(self) -> bool:
        """Check if logging is enabled."""
        return self.config.get('enabled', True)

    @property
    def base_folder(self) -> str:
        """Get the base folder name for API call logs."""
        return self.config.get('base_folder', 'api_calls')

    @property
    def save_schema(self) -> bool:
        """Check if schema should be saved."""
        return self.config.get('save_schema', True)

    @property
    def truncate_base64(self) -> bool:
        """Check if base64 images should be truncated."""
        return self.config.get('truncate_base64', True)

    @property
    def extract_content(self) -> bool:
        """Check if large content should be extracted to separate files."""
        return self.config.get('extract_content', True)


    def save_request(
        self,
        context,
        step_id: str,
        provider: str,
        model: str,
        request_params: Dict[str, Any],
        output_schema: Optional[Dict[str, Any]] = None,
        metadata: Optional[Dict[str, Any]] = None
    ) -> Optional[str]:
        """
        Save API request to filesystem.

        Args:
            context: Execution context with services (project_folder, logger)
            step_id: Current workflow step ID
            provider: Provider name (e.g., 'openai', 'anthropic')
            model: Model name being used
            request_params: The request parameters being sent to the API
            output_schema: Optional JSON schema for structured output
            metadata: Optional additional metadata to save

        Returns:
            Path to the call directory, or None if saving failed/disabled
        """
        if not self.enabled:
            return None

        try:
            project_folder = context.services.get('project_folder')
            if hasattr(context, 'logger'):
                context.logger.info(f"[CALL_LOGGER] save_request: project_folder={project_folder}")
            if not project_folder:
                if hasattr(context, 'logger'):
                    context.logger.warning(f"[CALL_LOGGER] save_request: project_folder is empty/None, skipping save")
                return None

            # Generate call directory
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S_%f")
            call_dir_name = f"{step_id}_{provider}_{timestamp}"
            call_dir = os.path.join(project_folder, 'ws', self.base_folder, call_dir_name)
            os.makedirs(call_dir, exist_ok=True)

            # Store for save_response
            self._current_call_dir = call_dir
            self._current_provider = provider
            self._current_metadata = {
                'step_id': step_id,
                'provider': provider,
                'model': model,
                'timestamp': timestamp,
                **(metadata or {})
            }

            # Make a deep copy to avoid modifying original
            params_copy = copy.deepcopy(request_params)

            # Sanitize base64 images first
            if self.truncate_base64:
                self._sanitize_recursive(params_copy)

            # Extract large content to separate files
            if self.extract_content:
                self._extract_and_replace_content(
                    params_copy, call_dir, provider, "request"
                )

            # Save main request file
            request_file = os.path.join(call_dir, 'request.json')
            with open(request_file, 'w', encoding='utf-8') as f:
                json.dump(params_copy, f, indent=2)

            # Save schema if provided and enabled
            if output_schema and self.save_schema:
                schema_file = os.path.join(call_dir, 'schema.json')
                with open(schema_file, 'w', encoding='utf-8') as f:
                    json.dump(output_schema, f, indent=2)

            # Save metadata
            if self._current_metadata:
                metadata_file = os.path.join(call_dir, 'metadata.json')
                with open(metadata_file, 'w', encoding='utf-8') as f:
                    json.dump(self._current_metadata, f, indent=2)

            return call_dir

        except Exception as e:
            if hasattr(context, 'logger'):
                context.logger.debug(f"Failed to save API request: {e}")
            return None

    def save_response(
        self,
        context,
        response: Any,
        usage: Optional[Dict[str, Any]] = None,
        error: Optional[str] = None
    ) -> bool:
        """
        Save API response to filesystem.

        Args:
            context: Execution context with logger
            response: The API response object
            usage: Optional token usage information
            error: Optional error message if the call failed

        Returns:
            True if saved successfully, False otherwise
        """
        if not self.enabled:
            return False

        if not self._current_call_dir:
            return False

        try:
            call_dir = self._current_call_dir
            provider = self._current_provider or "unknown"

            # Convert response to dict
            response_dict = self._serialize_response(response)

            # Add usage info if provided
            if usage:
                response_dict['_usage'] = usage

            # Add error info if provided
            if error:
                response_dict['_error'] = error

            # Extract large content to separate files
            if self.extract_content:
                self._extract_and_replace_content(
                    response_dict, call_dir, provider, "response"
                )

            response_file = os.path.join(call_dir, 'response.json')
            with open(response_file, 'w', encoding='utf-8') as f:
                json.dump(response_dict, f, indent=2, default=str)

            # Clear current call state
            self._current_call_dir = None
            self._current_provider = None
            self._current_metadata = {}

            return True

        except Exception as e:
            if hasattr(context, 'logger'):
                context.logger.debug(f"Failed to save API response: {e}")
            return False

    def _extract_and_replace_content(
        self,
        data: Dict[str, Any],
        call_dir: str,
        provider: str,
        data_type: str  # "request" or "response"
    ) -> None:
        """
        Extract large text content to separate files and replace with $ref.

        Args:
            data: The data dict to process (modified in place)
            call_dir: Directory to save extracted files
            provider: Provider name for extraction rules
            data_type: "request" or "response"
        """
        rules = EXTRACTION_RULES.get(provider, {}).get(data_type, [])

        # Track extracted files for unique naming
        extracted_count = 0

        for path_pattern, name_template in rules:
            extractions = self._find_content_by_pattern(data, path_pattern)

            for path_indices, value, parent, key in extractions:
                if not isinstance(value, str):
                    continue

                # Generate filename from template
                filename = self._generate_filename(name_template, path_indices, value)

                # Write content to file
                filepath = os.path.join(call_dir, filename)
                self._write_content_file(filepath, value)

                # Replace in data with $ref
                parent[key] = {"$ref": filename, "type": "text"}
                extracted_count += 1

    def _find_content_by_pattern(
        self,
        data: Any,
        pattern: str
    ) -> List[Tuple[List[int], Any, Dict, str]]:
        """
        Find content matching a path pattern.

        Args:
            data: Data to search
            pattern: Path pattern like "messages[].content[].text"

        Returns:
            List of (indices, value, parent_dict, key) tuples
        """
        results = []
        parts = pattern.replace("[]", "[*]").split(".")
        self._find_by_parts(data, parts, [], results)
        return results

    def _find_by_parts(
        self,
        data: Any,
        parts: List[str],
        indices: List[int],
        results: List[Tuple[List[int], Any, Dict, str]]
    ) -> None:
        """Recursive helper for pattern matching."""
        if not parts:
            return

        part = parts[0]
        remaining = parts[1:]

        # Handle array wildcard
        if part.endswith("[*]"):
            field_name = part[:-3]
            if field_name:
                # Access field first, then iterate
                if isinstance(data, dict) and field_name in data:
                    arr = data[field_name]
                    if isinstance(arr, list):
                        for i, item in enumerate(arr):
                            self._find_by_parts(item, remaining, indices + [i], results)
            else:
                # Just [*] - data itself is array
                if isinstance(data, list):
                    for i, item in enumerate(data):
                        self._find_by_parts(item, remaining, indices + [i], results)
        else:
            # Regular field access
            if isinstance(data, dict) and part in data:
                if not remaining:
                    # This is the target field
                    results.append((indices, data[part], data, part))
                else:
                    self._find_by_parts(data[part], remaining, indices, results)

    def _generate_filename(
        self,
        template: str,
        indices: List[int],
        content: str
    ) -> str:
        """
        Generate filename from template and indices.

        Args:
            template: Name template like "message_{i}_content_{j}"
            indices: List of array indices
            content: The content string (to determine extension)

        Returns:
            Filename like "message_0_content_1.txt"
        """
        # Replace {i}, {j}, etc. with actual indices
        name = template
        placeholders = ['{i}', '{j}', '{k}', '{l}']
        for idx, placeholder in zip(indices, placeholders):
            name = name.replace(placeholder, str(idx))

        # Remove any unreplaced placeholders
        for placeholder in placeholders:
            name = name.replace(placeholder, '0')

        # Determine extension based on content
        ext = self._get_content_extension(content)
        return f"{name}{ext}"

    def _get_content_extension(self, content: str) -> str:
        """
        Determine file extension based on content type.

        Args:
            content: The text content

        Returns:
            Extension like ".txt" or ".json"
        """
        # Try to parse as JSON
        try:
            json.loads(content)
            return ".json"
        except (json.JSONDecodeError, TypeError):
            return ".txt"

    def _write_content_file(self, filepath: str, content: str) -> None:
        """
        Write content to file, formatting JSON if applicable.

        Args:
            filepath: Full path to file
            content: Content to write
        """
        if filepath.endswith(".json"):
            # Pretty-print JSON
            try:
                parsed = json.loads(content)
                with open(filepath, 'w', encoding='utf-8') as f:
                    json.dump(parsed, f, indent=2, ensure_ascii=False)
                return
            except (json.JSONDecodeError, TypeError):
                # Fall back to writing as text
                filepath = filepath[:-5] + ".txt"

        with open(filepath, 'w', encoding='utf-8') as f:
            f.write(content)

    def _extract_generic_large_text(
        self,
        data: Any,
        call_dir: str,
        prefix: str,
        start_count: int
    ) -> int:
        """
        Generic extraction for any remaining large text fields.

        Args:
            data: Data to search
            call_dir: Directory to save files
            prefix: Filename prefix
            start_count: Starting counter for unique filenames

        Returns:
            Number of fields extracted
        """
        count = start_count

        def extract_recursive(obj: Any, parent: Any = None, key: Any = None):
            nonlocal count
            if isinstance(obj, dict):
                for k, v in list(obj.items()):
                    if isinstance(v, str):
                        # Check if not already replaced
                        if not (isinstance(v, dict) and "$ref" in v):
                            ext = self._get_content_extension(v)
                            filename = f"{prefix}_{count}{ext}"
                            filepath = os.path.join(call_dir, filename)
                            self._write_content_file(filepath, v)
                            obj[k] = {"$ref": filename, "type": "text"}
                            count += 1
                    elif isinstance(v, (dict, list)):
                        extract_recursive(v, obj, k)
            elif isinstance(obj, list):
                for i, item in enumerate(obj):
                    if isinstance(item, (dict, list)):
                        extract_recursive(item, obj, i)

        extract_recursive(data)
        return count

    def _serialize_response(self, response: Any) -> Dict[str, Any]:
        """
        Serialize a response object to a dictionary.

        Args:
            response: The response object (Pydantic model, dict, or other)

        Returns:
            Dictionary representation of the response
        """
        if response is None:
            return {"_error": "Response was None"}

        if isinstance(response, dict):
            return copy.deepcopy(response)

        # Try Pydantic v2 method
        try:
            return response.model_dump()
        except AttributeError:
            pass

        # Try Pydantic v1 method
        try:
            return response.dict()
        except AttributeError:
            pass

        # Try __dict__
        try:
            return dict(response.__dict__)
        except (AttributeError, TypeError):
            pass

        # Last resort: str representation
        return {"_raw": str(response)}

    def _sanitize_for_logging(self, data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Sanitize data for logging by truncating large content like base64 images.

        Args:
            data: The data dictionary to sanitize

        Returns:
            Sanitized copy of the data
        """
        if not self.truncate_base64:
            return data

        sanitized = copy.deepcopy(data)
        self._sanitize_recursive(sanitized)
        return sanitized

    def _sanitize_recursive(self, obj: Any) -> None:
        """
        Recursively sanitize an object by truncating base64 content.

        Args:
            obj: Object to sanitize in place
        """
        if isinstance(obj, dict):
            for key, value in obj.items():
                # Handle base64 image URLs
                if key in ("url", "image_url", "data") and isinstance(value, str):
                    if value.startswith("data:image/") and "base64," in value:
                        prefix = value.split("base64,")[0] + "base64,"
                        obj[key] = prefix + "...[truncated]"
                elif isinstance(value, (dict, list)):
                    self._sanitize_recursive(value)
        elif isinstance(obj, list):
            for item in obj:
                if isinstance(item, (dict, list)):
                    self._sanitize_recursive(item)


# Default singleton instance
_default_logger: Optional[APICallLogger] = None


def get_api_call_logger(config: Optional[Dict[str, Any]] = None) -> APICallLogger:
    """
    Get the API call logger instance.

    Args:
        config: Optional configuration to use when creating a new instance

    Returns:
        APICallLogger instance
    """
    global _default_logger
    if _default_logger is None:
        _default_logger = APICallLogger(config)
    return _default_logger


def set_api_call_logger(logger: APICallLogger) -> None:
    """
    Set a custom API call logger instance.

    Args:
        logger: Custom APICallLogger instance or subclass
    """
    global _default_logger
    _default_logger = logger
