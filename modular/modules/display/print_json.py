"""
Print JSON Module - Display JSON data in readable format
"""

import json
from typing import Dict, Any, List
from engine.module_interface import ExecutableModule, ModuleInput, ModuleOutput, ModuleExecutionError


class PrintJSONModule(ExecutableModule):
    """
    Module for displaying JSON data in readable format.

    Inputs:
        - data: JSON data to display (object, array, or string)
        - title: Optional title to display before JSON (default: "")
        - indent: Indentation level (default: 2)
        - max_depth: Maximum nesting depth to display (default: None = unlimited)

    Outputs:
        - (none)
    """

    @property
    def module_id(self) -> str:
        return "display.print_json"

    @property
    def inputs(self) -> List[ModuleInput]:
        return [
            ModuleInput(
                name="data",
                type="object",
                required=True,
                description="JSON data to display"
            ),
            ModuleInput(
                name="title",
                type="string",
                required=False,
                default="",
                description="Optional title to display before JSON"
            ),
            ModuleInput(
                name="pretty",
                type="boolean",
                required=False,
                default=False,
                description="Pretty print with labels and structured format (default: False)"
            ),
            ModuleInput(
                name="indent",
                type="number",
                required=False,
                default=2,
                description="Indentation level"
            ),
            ModuleInput(
                name="max_depth",
                type="number",
                required=False,
                default=None,
                description="Maximum nesting depth to display"
            )
        ]

    @property
    def outputs(self) -> List[ModuleOutput]:
        return []

    def execute(self, inputs: Dict[str, Any], context) -> Dict[str, Any]:
        """Execute JSON display"""
        try:
            data = inputs['data']
            title = self.get_input_value(inputs, 'title')
            pretty = self.get_input_value(inputs, 'pretty')
            indent = int(self.get_input_value(inputs, 'indent'))
            max_depth = self.get_input_value(inputs, 'max_depth')

            # Parse if string
            if isinstance(data, str):
                try:
                    data = json.loads(data)
                except json.JSONDecodeError:
                    # If not valid JSON, just display as string
                    if title:
                        context.logger.info(title)
                    context.logger.info(data)
                    return {}

            # Display title if provided
            if title:
                context.logger.info("")
                context.logger.info(title)
                context.logger.info("=" * len(title))

            if pretty:
                # Pretty print mode - human-readable format
                self._pretty_print(data, context, level=0)
            else:
                # Standard JSON mode
                if max_depth is not None:
                    # Limit depth
                    limited_data = self._limit_depth(data, int(max_depth))
                    formatted = json.dumps(limited_data, indent=indent, ensure_ascii=False)
                else:
                    formatted = json.dumps(data, indent=indent, ensure_ascii=False)

                # Display each line
                for line in formatted.split('\n'):
                    context.logger.info(line)

            context.logger.info("")

            return {}

        except Exception as e:
            raise ModuleExecutionError(
                self.module_id,
                f"Failed to display JSON: {str(e)}",
                e
            )

    def _limit_depth(self, obj: Any, max_depth: int, current_depth: int = 0) -> Any:
        """Limit nesting depth of object"""
        if current_depth >= max_depth:
            if isinstance(obj, dict):
                return f"<dict with {len(obj)} keys>"
            elif isinstance(obj, list):
                return f"<list with {len(obj)} items>"
            else:
                return obj

        if isinstance(obj, dict):
            return {k: self._limit_depth(v, max_depth, current_depth + 1) for k, v in obj.items()}
        elif isinstance(obj, list):
            return [self._limit_depth(item, max_depth, current_depth + 1) for item in obj]
        else:
            return obj

    def _pretty_print(self, obj: Any, context, level: int = 0) -> None:
        """Pretty print JSON data in human-readable format"""
        indent = "  " * level

        if isinstance(obj, dict):
            for key, value in obj.items():
                # Format key as title (convert snake_case to Title Case)
                formatted_key = key.replace("_", " ").title()

                if isinstance(value, dict):
                    # Nested object - print header and recurse
                    context.logger.info("")
                    context.logger.info(f"{indent}{formatted_key}:")
                    self._pretty_print(value, context, level + 1)
                elif isinstance(value, list):
                    # Array - print header and items
                    context.logger.info("")
                    context.logger.info(f"{indent}{formatted_key}:")
                    for i, item in enumerate(value, 1):
                        if isinstance(item, dict):
                            # Object in array - show index and recurse
                            context.logger.info(f"{indent}  [{i}]")
                            self._pretty_print(item, context, level + 2)
                        else:
                            # Simple value in array
                            context.logger.info(f"{indent}  - {item}")
                else:
                    # Simple key-value pair
                    context.logger.info(f"{indent}{formatted_key}: {value}")
        elif isinstance(obj, list):
            # Top-level array
            for i, item in enumerate(obj, 1):
                if isinstance(item, dict):
                    context.logger.info(f"{indent}[{i}]")
                    self._pretty_print(item, context, level + 1)
                else:
                    context.logger.info(f"{indent}- {item}")
        else:
            # Simple value
            context.logger.info(f"{indent}{obj}")
