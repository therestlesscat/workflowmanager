"""
Templated Display Module
Display structured data using customizable templates for prefix, items, and suffix
"""

from typing import Dict, Any, List
from engine.module_interface import Module, ModuleInput, ModuleOutput, ModuleExecutionError
import re


class PrintTemplatedModule(Module):
    """Display structured data with template-based formatting"""

    @property
    def module_id(self) -> str:
        return "display.print_templated"

    @property
    def inputs(self) -> List[ModuleInput]:
        return [
            ModuleInput(
                name="data",
                type="any",
                required=True,
                description="Data to display (object or array)"
            ),
            ModuleInput(
                name="items_path",
                type="string",
                required=True,
                description="Path to array of items to iterate (e.g., 'themes', 'themes[*].options')"
            ),
            ModuleInput(
                name="prefix_template",
                type="string",
                required=False,
                default="",
                description="Template to print once before items"
            ),
            ModuleInput(
                name="item_template",
                type="string",
                required=True,
                description="Template to print for each item (use {{field}} for substitution)"
            ),
            ModuleInput(
                name="suffix_template",
                type="string",
                required=False,
                default="",
                description="Template to print once after items"
            ),
            ModuleInput(
                name="item_separator",
                type="string",
                required=False,
                default="\n",
                description="Separator between items"
            ),
            ModuleInput(
                name="index_var",
                type="string",
                required=False,
                default="index",
                description="Variable name for item index (1-based)"
            ),
            ModuleInput(
                name="parent_index_var",
                type="string",
                required=False,
                default="parent_index",
                description="Variable name for parent index when using nested paths"
            ),
            ModuleInput(
                name="offset",
                type="integer",
                required=False,
                default=0,
                description="Number of items to skip from the beginning"
            ),
            ModuleInput(
                name="limit",
                type="integer",
                required=False,
                default=None,
                description="Maximum number of items to display"
            )
        ]

    @property
    def outputs(self) -> List[ModuleOutput]:
        return []

    def execute(self, inputs: Dict[str, Any], context) -> Dict[str, Any]:
        """Display data using templates"""
        try:
            import json

            data = inputs['data']
            items_path = inputs['items_path']
            prefix_template = self.get_input_value(inputs, 'prefix_template')
            item_template = inputs['item_template']
            suffix_template = self.get_input_value(inputs, 'suffix_template')
            item_separator = self.get_input_value(inputs, 'item_separator')
            index_var = self.get_input_value(inputs, 'index_var')
            parent_index_var = self.get_input_value(inputs, 'parent_index_var')
            offset = self.get_input_value(inputs, 'offset') or 0
            limit = self.get_input_value(inputs, 'limit')

            # Parse data if string
            if isinstance(data, str):
                data = json.loads(data)

            # Print prefix
            if prefix_template:
                rendered = self._render_template(prefix_template, data, {})
                context.logger.info(rendered)

            # If no items_path, just print prefix/suffix and exit
            if not items_path:
                if suffix_template:
                    rendered = self._render_template(suffix_template, data, {})
                    context.logger.info(rendered)
                return {}

            # Get items array based on path
            items = self._get_items_from_path(data, items_path)

            # Apply offset and limit
            if offset > 0:
                items = items[offset:]
            if limit is not None:
                items = items[:limit]

            # Print each item
            for idx, item in enumerate(items, 1):
                # Build context for this item
                item_context = {
                    index_var: idx,
                }

                parent_data = None

                # If item is a tuple (parent_idx, parent_obj, child_item), unpack it
                if isinstance(item, tuple) and len(item) == 3:
                    item_context[parent_index_var] = item[0]
                    parent_data = item[1]
                    item = item[2]
                # Legacy support for 2-element tuples (parent_idx, child_item)
                elif isinstance(item, tuple) and len(item) == 2:
                    item_context[parent_index_var] = item[0]
                    item = item[1]

                rendered = self._render_template(item_template, item, item_context, parent_data)
                context.logger.info(rendered)

                # Print separator between items (but not after last)
                if idx < len(items) and item_separator:
                    context.logger.info(item_separator.replace('\\n', '\n'))

            # Print suffix
            if suffix_template:
                rendered = self._render_template(suffix_template, data, {})
                context.logger.info(rendered)

            return {}

        except Exception as e:
            raise ModuleExecutionError(
                self.module_id,
                f"Failed to display templated output: {str(e)}",
                e
            )

    def _get_items_from_path(self, data: Any, path: str) -> List[Any]:
        """Extract items array from data using path notation"""
        # Handle nested paths like 'themes[*].options'
        if '[*]' in path:
            parts = path.split('[*]')
            parent_path = parts[0]
            child_path = parts[1].lstrip('.')

            # Get parent array
            parents = self._get_value_by_path(data, parent_path)
            if not isinstance(parents, list):
                raise ValueError(f"Path '{parent_path}' does not point to an array")

            # Flatten child items with parent index and parent object
            items = []
            for parent_idx, parent in enumerate(parents, 1):
                if child_path:
                    children = self._get_value_by_path(parent, child_path)
                    if isinstance(children, list):
                        for child in children:
                            items.append((parent_idx, parent, child))
                    else:
                        items.append((parent_idx, parent, children))
                else:
                    items.append((parent_idx, parent, parent))

            return items
        else:
            # Simple path
            items = self._get_value_by_path(data, path)
            if not isinstance(items, list):
                raise ValueError(f"Path '{path}' does not point to an array")
            return items

    def _get_value_by_path(self, data: Any, path: str) -> Any:
        """Get value from nested object using dot notation"""
        if not path:
            return data

        parts = path.split('.')
        current = data

        for part in parts:
            if isinstance(current, dict):
                current = current.get(part)
            else:
                raise ValueError(f"Cannot access '{part}' on non-dict value")

        return current

    def _hex_to_ansi_swatch(self, hex_color: str) -> str:
        """Convert HEX color to ANSI colored block for terminal display"""
        try:
            # Remove # if present
            hex_color = hex_color.lstrip('#')

            # Parse RGB values
            r = int(hex_color[0:2], 16)
            g = int(hex_color[2:4], 16)
            b = int(hex_color[4:6], 16)

            # Create ANSI 24-bit color escape sequence (background color)
            ansi_color = f"\033[48;2;{r};{g};{b}m"
            reset = "\033[0m"

            # Return colored block (two spaces for better visibility)
            return f"{ansi_color}  {reset}"
        except Exception:
            # If conversion fails, return empty string
            return "  "

    def _strip_ansi_codes(self, text: str) -> str:
        """Remove ANSI escape codes from a string"""
        ansi_escape = re.compile(r'\x1B(?:[@-Z\\-_]|\[[0-?]*[ -/]*[@-~])')
        return ansi_escape.sub('', text)

    def _pad_with_ansi(self, text: str, width: int) -> str:
        """Pad a string to a specific width, accounting for ANSI codes"""
        visual_length = len(self._strip_ansi_codes(text))
        padding_needed = width - visual_length
        if padding_needed > 0:
            return text + (' ' * padding_needed)
        return text

    def _apply_filter(self, value: Any, filter_name: str) -> str:
        """Apply a filter to a value"""
        if filter_name == 'ansi_swatch':
            return self._hex_to_ansi_swatch(str(value))
        elif filter_name == 'int':
            return str(int(float(value)))
        elif filter_name.startswith('pad:'):
            # pad:35 means pad to 35 chars with ANSI awareness
            try:
                width = int(filter_name.split(':')[1])
                return self._pad_with_ansi(str(value), width)
            except:
                return str(value)
        elif filter_name == 'join_lines':
            # Join array elements with newlines and indent
            if isinstance(value, list):
                return '\n    '.join(str(item) for item in value)
            return str(value)
        elif filter_name.startswith('join:'):
            # join:SEP - join array elements with custom separator
            try:
                sep = filter_name.split(':', 1)[1]
                if isinstance(value, list):
                    return sep.join(str(item) for item in value)
                return str(value)
            except:
                return str(value)
        elif filter_name == 'length':
            # Return length of string or array
            return str(len(str(value)))
        elif filter_name.startswith('add:'):
            # add:N - add N to the value
            try:
                n = int(filter_name.split(':')[1])
                return str(int(value) + n)
            except:
                return str(value)
        else:
            return str(value)

    def _render_template(self, template: str, data: Any, context: Dict[str, Any], parent_data: Any = None) -> str:
        """Render template with variable substitution and filters"""
        # Replace {{variable|filter}} or {{variable}} with values from data or context
        def replacer(match):
            full_expr = match.group(1)

            # Check for filter: variable|filter
            if '|' in full_expr:
                parts = full_expr.split('|')
                var_name = parts[0].strip()
                filter_name = parts[1].strip()
            else:
                var_name = full_expr.strip()
                filter_name = None

            # Special case: {{.}} means current item
            if var_name == '.':
                value = data
            # Check for parent. prefix (e.g., parent.set_id)
            elif var_name.startswith('parent.') and parent_data is not None:
                parent_field = var_name[7:]  # Remove 'parent.' prefix
                value = self._get_value_by_path(parent_data, parent_field)
            # Check context first (for index, parent_index, etc.)
            elif var_name in context:
                value = context[var_name]
            else:
                # Then check data
                value = self._get_value_by_path(data, var_name)

            if value is not None:
                # Apply filter if specified
                if filter_name:
                    return self._apply_filter(value, filter_name)
                return str(value)

            return match.group(0)  # Return original if not found

        rendered = re.sub(r'\{\{([^}]+)\}\}', replacer, template)

        # Deduplicate suffixes to handle cases where content already includes appended values
        rendered = self._deduplicate_suffixes(rendered)

        return rendered

    def _deduplicate_suffixes(self, text: str) -> str:
        """
        Remove duplicate suffixes from text.

        Detects patterns where a line ends with "content suffix suffix"
        and removes the duplicate suffix.

        Example: "Hello world 🌸🦋 🌸🦋" -> "Hello world 🌸🦋"

        This is generic and works for any duplicate suffix, not just emojis.
        """
        lines = text.split('\n')
        deduplicated = []

        for line in lines:
            # Check if line has duplicate suffix
            # Split by last space and check if the parts before and after are similar
            parts = line.rsplit(' ', 1)
            if len(parts) == 2:
                before, after = parts
                # Check if 'before' ends with 'after'
                if before.endswith(' ' + after):
                    # Remove the duplicate suffix
                    line = before

            deduplicated.append(line)

        return '\n'.join(deduplicated)
