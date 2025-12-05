"""
API Call Module - Generic HTTP API call
"""

import json
import os
from typing import Dict, Any, List
from engine.module_interface import ExecutableModule, ModuleInput, ModuleOutput, ModuleExecutionError


class APICallModule(ExecutableModule):
    """
    Module for making generic HTTP API calls.

    Inputs:
        - url: API endpoint URL
        - method: HTTP method (GET, POST, PUT, DELETE, etc.)
        - headers: HTTP headers (optional)
        - body: Request body for POST/PUT (optional)
        - timeout: Request timeout in seconds (default: 30)

    Outputs:
        - response: Response body (parsed as JSON if possible)
        - status_code: HTTP status code
        - headers: Response headers
    """

    @property
    def module_id(self) -> str:
        return "api.call"

    @property
    def inputs(self) -> List[ModuleInput]:
        return [
            ModuleInput(
                name="url",
                type="string",
                required=True,
                description="API endpoint URL"
            ),
            ModuleInput(
                name="method",
                type="string",
                required=False,
                default="GET",
                description="HTTP method (GET, POST, PUT, DELETE, etc.)"
            ),
            ModuleInput(
                name="headers",
                type="object",
                required=False,
                default=None,
                description="HTTP headers"
            ),
            ModuleInput(
                name="body",
                type="object",
                required=False,
                default=None,
                description="Request body (will be JSON-encoded)"
            ),
            ModuleInput(
                name="timeout",
                type="number",
                required=False,
                default=30,
                description="Request timeout in seconds"
            )
        ]

    @property
    def outputs(self) -> List[ModuleOutput]:
        return [
            ModuleOutput(
                name="response",
                type="object",
                description="Response body (parsed as JSON if possible)"
            ),
            ModuleOutput(
                name="status_code",
                type="number",
                description="HTTP status code"
            ),
            ModuleOutput(
                name="headers",
                type="object",
                description="Response headers"
            )
        ]

    def execute(self, inputs: Dict[str, Any], context) -> Dict[str, Any]:
        """Execute API call"""
        try:
            import requests
        except ImportError:
            raise ModuleExecutionError(
                self.module_id,
                "requests library not installed. Install with: pip install requests",
                None
            )

        try:
            url = inputs['url']
            method = self.get_input_value(inputs, 'method').upper()
            headers = self.get_input_value(inputs, 'headers') or {}
            body = self.get_input_value(inputs, 'body')
            timeout = self.get_input_value(inputs, 'timeout')

            context.logger.debug(f"Making {method} request to {url}")

            # Prepare request kwargs
            kwargs = {
                "headers": headers,
                "timeout": timeout
            }

            # Add body for POST/PUT/PATCH
            if body is not None and method in ["POST", "PUT", "PATCH"]:
                kwargs["json"] = body

            # Make request
            response = requests.request(method, url, **kwargs)

            # Try to parse response as JSON
            try:
                response_data = response.json()
            except (json.JSONDecodeError, ValueError):
                response_data = {"text": response.text}

            context.logger.info(f"✓ API call completed: {response.status_code}")

            return {
                "response": response_data,
                "status_code": response.status_code,
                "headers": dict(response.headers)
            }

        except requests.exceptions.Timeout:
            raise ModuleExecutionError(
                self.module_id,
                f"Request timed out after {timeout} seconds",
                None
            )
        except requests.exceptions.ConnectionError as e:
            raise ModuleExecutionError(
                self.module_id,
                f"Connection error: {str(e)}",
                e
            )
        except requests.exceptions.RequestException as e:
            raise ModuleExecutionError(
                self.module_id,
                f"Request failed: {str(e)}",
                e
            )
        except Exception as e:
            raise ModuleExecutionError(
                self.module_id,
                f"Unexpected error: {str(e)}",
                e
            )
