"""
Mixin classes for shared functionality across interaction strategies.

These mixins provide reusable methods that multiple strategies need,
avoiding code duplication while maintaining the Strategy pattern.
"""

import logging
from typing import Any, List, Optional
from ui.tui.colors import Colors
from contracts.template_validator import TemplateValidator
from .ux_utils import get_ux_value

_logger = logging.getLogger(__name__)


class InputMixin:
    """
    Mixin for input/output operations.

    Provides logging and user input methods. Expects the class to have
    a 'handler' attribute with _log, _prompt, etc. methods, OR to have
    these methods directly (for CLIInteractionHandler itself).
    """

    def _log(self, message: str):
        """Log a message."""
        if hasattr(self, 'handler'):
            self.handler._log(message)
        elif hasattr(self, 'logger') and self.logger:
            self.logger.info(message)
        else:
            print(message)

    def _log_warning(self, message: str):
        """Log a warning."""
        if hasattr(self, 'handler'):
            self.handler._log_warning(message)
        elif hasattr(self, 'logger') and self.logger:
            self.logger.warning(message)
        else:
            print(f"Warning: {message}")

    def _prompt(self, prompt: str) -> str:
        """Get user input."""
        if hasattr(self, 'handler'):
            return self.handler._prompt(prompt)
        elif hasattr(self, 'router') and self.router:
            return self.router.prompt(prompt)
        return input(prompt).strip()

    def _prompt_multiline(self, prompt: str) -> str:
        """Get multiline input."""
        if hasattr(self, 'handler'):
            return self.handler._prompt_multiline(prompt)

        # Fallback implementation
        try:
            from prompt_toolkit import prompt as pt_prompt
            from prompt_toolkit.key_binding import KeyBindings

            kb = KeyBindings()

            @kb.add('escape', 'enter')
            @kb.add('c-d')
            def _(event):
                event.current_buffer.validate_and_handle()

            result = pt_prompt(prompt, multiline=True, key_bindings=kb)
            return result.strip()
        except ImportError:
            return input(prompt).strip()

    def _get_multiline_input(self) -> str:
        """Get multiline input from user."""
        try:
            from prompt_toolkit import prompt as pt_prompt
            from prompt_toolkit.key_binding import KeyBindings

            kb = KeyBindings()

            @kb.add('escape', 'enter')
            @kb.add('c-d')
            def _(event):
                event.current_buffer.validate_and_handle()

            result = pt_prompt("> ", multiline=True, key_bindings=kb)
            return result.strip()
        except ImportError:
            return input("> ").strip()


class ColorMixin:
    """
    Mixin for color-related utilities.

    Provides methods for converting colors and getting time-based colors.
    """

    def _get_time_based_color(self, timestamp_str: str) -> str:
        """
        Get color based on how recently the option was used.
        Note: This is legacy - prefer using _metadata.addons.color.
        """
        if not timestamp_str:
            return Colors.RESET

        try:
            from datetime import datetime
            timestamp = datetime.fromisoformat(timestamp_str.replace('Z', '+00:00'))
            now = datetime.now(timestamp.tzinfo) if timestamp.tzinfo else datetime.now()
            delta = now - timestamp
            hours = delta.total_seconds() / 3600

            if hours < 24:
                return Colors.MAGENTA
            elif hours < 72:
                return Colors.YELLOW
            elif hours < 120:
                return Colors.GREEN
            else:
                return Colors.BRIGHT_GREEN
        except:
            return Colors.RESET

    def _hex_to_ansi_swatch(self, hex_color: str) -> str:
        """Convert HEX color to ANSI colored block for terminal display."""
        if not hex_color:
            return "  "
        try:
            hex_color = hex_color.lstrip('#')
            r = int(hex_color[0:2], 16)
            g = int(hex_color[2:4], 16)
            b = int(hex_color[4:6], 16)
            return f"\033[48;2;{r};{g};{b}m  \033[0m"
        except (ValueError, IndexError):
            return "  "

    def _hex_to_ansi_fg(self, hex_color: str) -> str:
        """Convert HEX color to ANSI foreground color code."""
        if not hex_color:
            return ""
        try:
            hex_color = hex_color.lstrip('#')
            r = int(hex_color[0:2], 16)
            g = int(hex_color[2:4], 16)
            b = int(hex_color[4:6], 16)
            return f"\033[38;2;{r};{g};{b}m"
        except (ValueError, IndexError):
            return ""

    def _get_addon_display(self, item: dict) -> tuple:
        """
        Get color and suffix for an item based on embedded addon data.

        Supports both new _metadata.addons format and legacy _addon format.

        Returns:
            (ansi_color_code, suffix_string)
        """
        if not isinstance(item, dict):
            return "", ""

        # New format: _metadata.addons (flat merged dict)
        metadata = item.get('_metadata', {})
        addon_data = metadata.get('addons', {})

        # Fallback to legacy format: _addon
        if not addon_data:
            addon_data = item.get('_addon', {})

        if not addon_data:
            return "", ""

        color = ""
        suffix_parts = []

        if addon_data.get('color'):
            color = self._hex_to_ansi_fg(addon_data['color'])

        score = addon_data.get('score')
        if score is not None:
            suffix_parts.append(f"[{int(score)}%]")

        last_used = addon_data.get('last_used')
        if last_used:
            time_ago = self._format_time_ago(last_used)
            suffix_parts.append(f"(last: {time_ago})")

        suffix = " " + " ".join(suffix_parts) if suffix_parts else ""
        return color, suffix

    def _format_time_ago(self, timestamp_str: str) -> str:
        """Convert ISO timestamp to human-readable 'X ago' format."""
        from datetime import datetime
        try:
            timestamp = datetime.fromisoformat(timestamp_str.replace('Z', '+00:00'))
            now = datetime.now(timestamp.tzinfo) if timestamp.tzinfo else datetime.now()
            delta = now - timestamp

            if delta.days > 30:
                months = delta.days // 30
                return f"{months}mo ago"
            elif delta.days > 0:
                return f"{delta.days}d ago"
            elif delta.seconds > 3600:
                hours = delta.seconds // 3600
                return f"{hours}h ago"
            elif delta.seconds > 60:
                minutes = delta.seconds // 60
                return f"{minutes}m ago"
            else:
                return "just now"
        except:
            return "unknown"

    def _format_display_string(self, display_format: str, item: Any, location: str = "unknown") -> str:
        """
        Format a display string using Jinja2 templates with graceful error handling.

        Supports:
        - {{ field_name }} - Jinja2 variable substitution
        - {{ field_name | filter }} - Jinja2 filters (replace, join, etc.)
        - {{ value }} - for non-dict items, the item itself
        - {{ state.key }} - access to workflow state (via StateManager)
        - [color:field_name] - color swatch + hex value (pre-processed before Jinja2)

        Note: Display templates are ALWAYS resolved. This is a display mechanism,
        separate from resolver_schema which controls Jinja2 resolution of field values.

        On error, returns a helpful error message instead of failing silently.
        """
        import re
        from jinja2 import Template, UndefinedError

        result = display_format

        # Handle [color:field] syntax (pre-process before Jinja2)
        if isinstance(item, dict):
            color_pattern = r'\[color:(\w+)\]'
            for match in re.finditer(color_pattern, result):
                field_name = match.group(1)
                hex_value = item.get(field_name, '')
                if hex_value:
                    swatch = self._hex_to_ansi_swatch(hex_value)
                    replacement = f"{swatch} {hex_value}"
                else:
                    replacement = "     "
                result = result.replace(match.group(0), replacement)

        # Build Jinja2 context
        context = {}

        # Add item fields to context
        if isinstance(item, dict):
            context.update(item)
        else:
            context['value'] = item

        # Add state to context (if StateManager is available)
        try:
            from tui.state_manager import get_current_state
            context['state'] = get_current_state()
        except ImportError:
            context['state'] = {}

        # Validate template before rendering (Phase 1: Graceful Template Fallback)
        validator = TemplateValidator()

        # Log warnings for missing state references
        missing_state_keys = validator.log_missing_refs(result, context, location)

        # Validate the full template
        validation = validator.validate_template(result, context, location)

        if not validation.valid:
            error_msg = validation.get_error_message()
            _logger.warning(
                f"[TemplateValidator] Template validation failed at {location}: {error_msg}"
            )
            # Return helpful error message instead of raw data
            raw_display = self._get_raw_display(item)
            return f"[TEMPLATE ERROR: {error_msg}] {raw_display}"

        # Render Jinja2 template
        try:
            template = Template(result)
            return template.render(**context)
        except UndefinedError as e:
            _logger.warning(f"[TemplateValidator] Undefined error at {location}: {e}")
            raw_display = self._get_raw_display(item)
            return f"[RENDER ERROR: {e}] {raw_display}"
        except Exception as e:
            _logger.warning(f"[TemplateValidator] Render error at {location}: {e}")
            raw_display = self._get_raw_display(item)
            return f"[ERROR: {e}] {raw_display}"

    def _get_raw_display(self, item: Any) -> str:
        """Get a concise raw display of an item for error messages."""
        if isinstance(item, dict):
            # Show key fields if available
            name = item.get('name') or item.get('label') or item.get('title')
            if name:
                return f"Raw: {name}"
            # Show first few keys
            keys = list(item.keys())[:3]
            return f"Raw: {{{', '.join(keys)}...}}"
        return f"Raw: {str(item)[:50]}"


class SchemaRenderMixin(InputMixin, ColorMixin):
    """
    Mixin for schema-based rendering.

    Provides methods to display data according to JSON Schema with display hints.
    Inherits from InputMixin and ColorMixin as it uses their methods.

    Display templates ({{ label }}, {{ description }}) are ALWAYS resolved by
    _format_display_string(). This is a display mechanism, separate from resolver_schema.

    The resolver_schema from InteractionRequest controls Jinja2 resolution of field
    values (e.g., {{ state.x }}), not display templates.
    """

    # Instance variable for client-side field resolution (resolver: "client")
    _resolver_schema: Optional[dict] = None

    def _set_resolver_context(self, resolver_schema: Optional[dict]) -> None:
        """
        Store resolver_schema for client-side field resolution.

        Fields with resolver: "client" should have their Jinja2 expressions
        resolved by TUI with state context BEFORE using their values.

        Note: Display templates ({{ label }}) are handled separately by
        _format_display_string() and always work regardless of resolver_schema.

        Args:
            resolver_schema: The resolver_schema from InteractionRequest
        """
        self._resolver_schema = resolver_schema

    def _display_review_content(self, data: Any, schema: dict, indent: int = 0) -> None:
        """Recursively display content for review mode using schema."""
        prefix = "  " * indent

        if not schema:
            if isinstance(data, dict):
                for key, value in data.items():
                    display_label = key.replace('_', ' ').title()
                    if isinstance(value, dict):
                        self._log(f"{prefix}{Colors.CYAN}{display_label}:{Colors.RESET}")
                        self._display_review_content(value, {}, indent + 1)
                    elif isinstance(value, str):
                        self._log(f"{prefix}{Colors.CYAN}{display_label}:{Colors.RESET}")
                        self._log(f"{prefix}  {value}")
                    else:
                        self._log(f"{prefix}{display_label}: {value}")
            elif isinstance(data, str):
                self._log(f"{prefix}{data}")
            else:
                self._log(f"{prefix}{data}")
            return

        schema_type = schema.get('type', 'object')
        properties = schema.get('properties', {})
        display_format = get_ux_value(schema, 'display_format')

        if display_format and isinstance(data, dict):
            formatted = self._format_display_string(display_format, data, "review_content")
            self._log(f"{prefix}{formatted}")
            return

        if schema_type == 'object' and isinstance(data, dict):
            for key, prop_schema in properties.items():
                if not get_ux_value(prop_schema, 'display', True):
                    continue

                value = data.get(key)
                if value is None:
                    continue

                prop_type = prop_schema.get('type', 'string')
                display_label = get_ux_value(prop_schema, 'display_label', key.replace('_', ' ').title())
                prop_display_format = get_ux_value(prop_schema, 'display_format')

                if prop_type == 'object' and isinstance(value, dict):
                    if prop_display_format:
                        formatted = self._format_display_string(prop_display_format, value, f"property:{key}")
                        self._log(f"{prefix}{Colors.CYAN}{display_label}:{Colors.RESET}")
                        self._log(f"{prefix}  {formatted}")
                    else:
                        self._log(f"{prefix}{Colors.CYAN}{display_label}:{Colors.RESET}")
                        self._display_review_content(value, prop_schema, indent + 1)
                elif prop_type == 'array' and isinstance(value, list):
                    self._log(f"{prefix}{Colors.CYAN}{display_label}:{Colors.RESET}")
                    for idx, item in enumerate(value, 1):
                        self._log(f"{prefix}  [{idx}] {item}")
                elif isinstance(value, str):
                    # Apply display_format if present (for Jinja2 templates like {{ value | replace('\n', ' ') }})
                    display_value = value
                    if prop_display_format:
                        display_value = self._format_display_string(prop_display_format, value, f"property:{key}")

                    if get_ux_value(prop_schema, 'highlight', False):
                        highlight_color = get_ux_value(prop_schema, 'highlight_color')
                        if highlight_color:
                            fg_color = self._hex_to_ansi_fg(highlight_color)
                            self._log(f"{prefix}{fg_color}► {display_label}: {display_value}{Colors.RESET}")
                        else:
                            self._log(f"{prefix}{Colors.BRIGHT_CYAN}► {display_label}: {display_value}{Colors.RESET}")
                    else:
                        self._log(f"{prefix}{Colors.CYAN}{display_label}:{Colors.RESET}")
                        self._log(f"{prefix}  {display_value}")
                else:
                    self._log(f"{prefix}{display_label}: {value}")

            for key, value in data.items():
                if key not in properties and value is not None:
                    display_label = key.replace('_', ' ').title()
                    if isinstance(value, dict):
                        self._log(f"{prefix}{Colors.CYAN}{display_label}:{Colors.RESET}")
                        self._display_review_content(value, {}, indent + 1)
                    elif isinstance(value, str):
                        self._log(f"{prefix}{Colors.CYAN}{display_label}:{Colors.RESET}")
                        self._log(f"{prefix}  {value}")
                    else:
                        self._log(f"{prefix}{display_label}: {value}")

        elif isinstance(data, str):
            self._log(f"{prefix}{data}")
        else:
            self._log(f"{prefix}{data}")

    def _display_schema_data(self, data: Any, schema: dict, multi_select: bool = False) -> List[dict]:
        """Display data according to schema and return list of selectable items."""
        selectable_items = []
        schema_type = schema.get('type')

        if schema_type == 'object':
            properties = schema.get('properties', {})
            additional_props = schema.get('additionalProperties', {})
            # Check if additionalProperties itself is selectable (for dynamic key objects)
            additional_props_selectable = get_ux_value(additional_props, 'selectable', False) if isinstance(additional_props, dict) else False

            if additional_props_selectable and isinstance(data, dict):
                item_schema = additional_props
                for idx, (key, item_data) in enumerate(data.items()):
                    label = key.replace('_', ' ').title()
                    if isinstance(item_data, dict):
                        label = item_data.get('label', label)

                    self._log(f"\n{Colors.YELLOW}{len(selectable_items) + 1}.{Colors.RESET} {Colors.BOLD}{label}{Colors.RESET}")
                    self._display_schema_fields(item_data, item_schema, indent=1)

                    selectable_items.append({
                        'indices': key,
                        'data': item_data,
                        'label': label
                    })
                return selectable_items

            for key, prop_schema in properties.items():
                if prop_schema.get('type') != 'array':
                    continue
                if not get_ux_value(prop_schema, 'display', True):
                    continue

                array_data = data.get(key, []) if isinstance(data, dict) else []
                items_schema = prop_schema.get('items', {})
                # Check selectable and display_format on items schema (describes the item itself)
                is_selectable = get_ux_value(items_schema, 'selectable', False)
                display_label = get_ux_value(prop_schema, 'display_label', key.replace('_', ' ').title())
                display_format = get_ux_value(items_schema, 'display_format')

                has_nested_selectable = self._has_nested_selectable(items_schema)

                # Check for highlight on array header
                highlight = get_ux_value(prop_schema, 'highlight', False)
                highlight_color = get_ux_value(prop_schema, 'highlight_color')

                if array_data:
                    self._log("")
                    if highlight and highlight_color:
                        fg_color = self._hex_to_ansi_fg(highlight_color)
                        self._log(f"{fg_color}{Colors.BOLD}── {display_label} ──{Colors.RESET}")
                    elif highlight:
                        self._log(f"{Colors.BRIGHT_CYAN}{Colors.BOLD}── {display_label} ──{Colors.RESET}")
                    else:
                        self._log(f"{Colors.BOLD}── {display_label} ──{Colors.RESET}")

                for item_idx, item in enumerate(array_data):
                    if is_selectable and not has_nested_selectable:
                        self._log(f"\n{Colors.YELLOW}{len(selectable_items) + 1}.{Colors.RESET}")
                        if display_format and isinstance(item, dict):
                            formatted = self._format_display_string(display_format, item, f"array:{key}[{item_idx}]")
                            self._log(f"  {formatted}")
                        else:
                            self._display_schema_fields(item, items_schema, indent=1)
                        selectable_items.append({
                            'indices': [key, item_idx],
                            'data': item,
                            'label': f"{display_label} {item_idx + 1}"
                        })
                    elif has_nested_selectable:
                        self._log("")
                        # Use highlight color for parent item header
                        if highlight and highlight_color:
                            fg_color = self._hex_to_ansi_fg(highlight_color)
                            self._log(f"{fg_color}{Colors.BOLD}{display_label} {item_idx + 1}:{Colors.RESET}")
                        elif highlight:
                            self._log(f"{Colors.BRIGHT_CYAN}{Colors.BOLD}{display_label} {item_idx + 1}:{Colors.RESET}")
                        else:
                            self._log(f"{Colors.BOLD}{display_label} {item_idx + 1}:{Colors.RESET}")
                        self._display_schema_fields(item, items_schema, indent=1)
                        child_items = self._display_nested_selectable(
                            item, items_schema, [key, item_idx], len(selectable_items) + 1
                        )
                        selectable_items.extend(child_items)
                    else:
                        self._log("")
                        # Use highlight color for item header
                        if highlight and highlight_color:
                            fg_color = self._hex_to_ansi_fg(highlight_color)
                            self._log(f"{fg_color}{Colors.BOLD}{display_label} {item_idx + 1}:{Colors.RESET}")
                        elif highlight:
                            self._log(f"{Colors.BRIGHT_CYAN}{Colors.BOLD}{display_label} {item_idx + 1}:{Colors.RESET}")
                        else:
                            self._log(f"{Colors.BOLD}{display_label} {item_idx + 1}:{Colors.RESET}")
                        self._display_schema_fields(item, items_schema, indent=1)

        elif schema_type == 'array':
            items_schema = schema.get('items', {})
            # Check selectable and display_format on items schema (describes the item itself)
            is_selectable = get_ux_value(items_schema, 'selectable', False)
            display_format = get_ux_value(items_schema, 'display_format')
            array_data = data if isinstance(data, list) else []

            # DEBUG: Log schema and data info
            _logger.debug(f"[SCHEMA] type=array, items.selectable={is_selectable}, items.display_format={display_format}")
            _logger.debug(f"[DATA] array_data type={type(array_data)}, len={len(array_data) if isinstance(array_data, list) else 'N/A'}")
            if array_data and len(array_data) > 0:
                _logger.debug(f"[DATA] first item: {array_data[0]}")

            for idx, item in enumerate(array_data):
                if is_selectable:
                    addon_color, addon_suffix = self._get_addon_display(item)
                    reset = Colors.RESET if addon_color else ""

                    label = ""
                    if isinstance(item, str):
                        label = item
                    elif isinstance(item, dict):
                        label = item.get('label') or item.get('name', '')

                    if display_format and isinstance(item, dict):
                        formatted = self._format_display_string(display_format, item, f"array_item[{idx}]")
                        self._log(f"{addon_color}{len(selectable_items) + 1}. {formatted}{addon_suffix}{reset}")
                    elif label:
                        self._log(f"{addon_color}{len(selectable_items) + 1}. {label}{addon_suffix}{reset}")
                        if isinstance(item, dict) and item.get('description'):
                            self._log(f"   {Colors.DIM}{item['description']}{Colors.RESET}")
                    else:
                        self._log(f"{addon_color}{len(selectable_items) + 1}.{addon_suffix}{reset}")
                        self._display_schema_fields(item, items_schema, indent=1)

                    selectable_items.append({
                        'indices': [idx],
                        'data': item,
                        'label': label or f"Item {idx + 1}"
                    })

        return selectable_items

    def _has_nested_selectable(self, schema: dict) -> bool:
        """Check if schema has any nested selectable arrays (items.selectable)."""
        if schema.get('type') != 'object':
            return False

        properties = schema.get('properties', {})
        for key, prop_schema in properties.items():
            if prop_schema.get('type') == 'array':
                items_schema = prop_schema.get('items', {})
                # Check selectable on items schema
                if get_ux_value(items_schema, 'selectable'):
                    return True
                if self._has_nested_selectable(items_schema):
                    return True
        return False

    def _display_nested_selectable(self, parent_data: Any, parent_schema: dict,
                                    parent_indices: List[int], start_number: int) -> List[dict]:
        """Display and collect nested selectable items."""
        selectable_items = []

        if parent_schema.get('type') != 'object':
            return selectable_items

        properties = parent_schema.get('properties', {})

        for key, prop_schema in properties.items():
            if prop_schema.get('type') != 'array':
                continue

            array_data = parent_data.get(key, []) if isinstance(parent_data, dict) else []
            items_schema = prop_schema.get('items', {})
            # Check selectable and display_format on items schema (describes the item itself)
            is_selectable = get_ux_value(items_schema, 'selectable', False)
            display_label = get_ux_value(prop_schema, 'display_label', key.replace('_', ' ').title())

            if is_selectable:
                display_format = get_ux_value(items_schema, 'display_format')
                self._log("")
                for child_idx, child_item in enumerate(array_data):
                    item_num = start_number + len(selectable_items)
                    self._log(f"  {Colors.YELLOW}{item_num}.{Colors.RESET}")
                    if display_format and isinstance(child_item, dict):
                        formatted = self._format_display_string(display_format, child_item, f"nested:{key}[{child_idx}]")
                        self._log(f"    {formatted}")
                    else:
                        self._display_schema_fields(child_item, items_schema, indent=2)

                    selectable_items.append({
                        'indices': parent_indices + [child_idx],
                        'data': child_item,
                        'parent_data': parent_data,
                        'label': f"{display_label} {child_idx + 1}"
                    })

        return selectable_items

    def _display_schema_fields(self, item: Any, schema: dict, indent: int = 0) -> None:
        """Display fields of an item according to schema."""
        prefix = "  " * indent

        if schema.get('type') != 'object':
            self._log(f"{prefix}{item}")
            return

        properties = schema.get('properties', {})

        for key, prop_schema in properties.items():
            if not get_ux_value(prop_schema, 'display', False):
                continue

            if prop_schema.get('type') == 'array':
                items_schema = prop_schema.get('items', {})
                # Skip selectable arrays (they are rendered separately)
                if get_ux_value(items_schema, 'selectable', False):
                    continue

                array_data = item.get(key, []) if isinstance(item, dict) else []
                if array_data:
                    display_label = get_ux_value(prop_schema, 'display_label', key.replace('_', ' ').title())
                    display_format = get_ux_value(prop_schema, 'display_format', 'list')

                    # Check for header-level highlight
                    highlight = get_ux_value(prop_schema, 'highlight', False)
                    highlight_color = get_ux_value(prop_schema, 'highlight_color')

                    if display_format == 'join':
                        joined = ' '.join(str(v) for v in array_data)
                        if highlight:
                            if highlight_color:
                                fg_color = self._hex_to_ansi_fg(highlight_color)
                                self._log(f"{prefix}{fg_color}► {display_label}: {joined}{Colors.RESET}")
                            else:
                                self._log(f"{prefix}{Colors.BRIGHT_CYAN}► {display_label}: {joined}{Colors.RESET}")
                        else:
                            self._log(f"{prefix}{display_label}: {joined}")
                    else:
                        self._log(f"{prefix}{display_label}:")
                        for idx, val in enumerate(array_data, 1):
                            self._log(f"{prefix}  [{idx}] {val}")
                continue

            value = item.get(key, '') if isinstance(item, dict) else ''
            if value:
                display_label = get_ux_value(prop_schema, 'display_label', key.replace('_', ' ').title())
                highlight = get_ux_value(prop_schema, 'highlight', False)
                highlight_color = get_ux_value(prop_schema, 'highlight_color')

                if highlight:
                    if highlight_color:
                        fg_color = self._hex_to_ansi_fg(highlight_color)
                        self._log(f"{prefix}{fg_color}► {display_label}: {value}{Colors.RESET}")
                    else:
                        self._log(f"{prefix}{Colors.BRIGHT_CYAN}► {display_label}: {value}{Colors.RESET}")
                else:
                    self._log(f"{prefix}{display_label}: {value}")

    def _render_display_before(self, display_before: dict) -> None:
        """Render display_before content based on its type."""
        if not display_before:
            return

        display_type = display_before.get('type', '')
        data = display_before.get('data', {})

        if display_type == 'elevenlabs_prompts':
            self._render_elevenlabs_prompts(data)
        else:
            self._log(f"\n{Colors.CYAN}{'=' * 80}{Colors.RESET}")
            if isinstance(data, dict):
                for key, value in data.items():
                    self._log(f"{key}: {value}")
            else:
                self._log(str(data))
            self._log(f"{Colors.CYAN}{'=' * 80}{Colors.RESET}\n")

    def _render_elevenlabs_prompts(self, data: dict) -> None:
        """Render ElevenLabs prompts in a formatted way."""
        self._log(f"\n{Colors.CYAN}{'=' * 80}{Colors.RESET}")
        self._log(f"{Colors.BOLD}ELEVENLABS PROMPTS{Colors.RESET}")
        self._log(f"{Colors.CYAN}{'=' * 80}{Colors.RESET}")

        track_title = data.get('track_title', 'Untitled')
        self._log(f"\n{Colors.BOLD}Track Title:{Colors.RESET} {track_title}")

        technical_prompt = data.get('elevenlabs_prompt_technical', '')
        if technical_prompt:
            self._log(f"\n{Colors.YELLOW}--- TECHNICAL PROMPT ---{Colors.RESET}")
            for line in technical_prompt.split('\n'):
                self._log(line)

        theatrical_prompt = data.get('elevenlabs_prompt_theatrical', '')
        if theatrical_prompt:
            self._log(f"\n{Colors.YELLOW}--- THEATRICAL PROMPT ---{Colors.RESET}")
            for line in theatrical_prompt.split('\n'):
                self._log(line)

        self._log("")


class RetryableMixin(InputMixin):
    """
    Mixin for retryable interaction handling.

    Provides methods to display retryable options and handle retry/continue/jump responses.
    """

    def _display_retryable_options(self, retryable: dict, group_names: List[str] = None) -> tuple:
        """
        Display options from retryable config.

        Returns:
            tuple: (shortcut_map, numbered_options)
        """
        if not retryable:
            return {}, []

        options = retryable.get('options', [])
        default_option = retryable.get('default_option')
        shortcut_map = {}
        numbered_options = []

        for opt in options:
            opt_id = opt.get('id', '')
            label = opt.get('label', opt_id)
            shortcut = opt.get('shortcut')
            mode = opt.get('mode', 'continue')

            is_default = (opt_id == default_option)

            if shortcut:
                shortcut_map[shortcut.lower()] = opt
                if is_default:
                    self._log(f"  {Colors.YELLOW}{shortcut}{Colors.RESET} - {label} {Colors.DIM}(default){Colors.RESET}")
                else:
                    self._log(f"  {Colors.YELLOW}{shortcut}{Colors.RESET} - {label}")
            elif mode == 'continue' and is_default:
                self._log(f"  {Colors.DIM}Enter - {label}{Colors.RESET}")
            else:
                numbered_options.append(opt)

        return shortcut_map, numbered_options

    def _display_retryable_numbered_options(self, numbered_options: List[dict], start_num: int) -> dict:
        """Display numbered options and return mapping."""
        number_map = {}
        for i, opt in enumerate(numbered_options, start_num):
            label = opt.get('label', opt.get('id', ''))
            self._log(f"  {i}. {label}")
            number_map[i] = opt
        return number_map

    def _handle_retryable_input(
        self,
        user_input: str,
        retryable: dict,
        shortcut_map: dict,
        number_map: dict,
        interaction_id: str,
        group_names: List[str] = None
    ) -> Optional['InteractionResponse']:
        """Handle user input against retryable options."""
        from contracts import InteractionResponse

        if not retryable:
            return None

        default_option = retryable.get('default_option')
        options = retryable.get('options', [])

        if not user_input and default_option:
            for opt in options:
                if opt.get('id') == default_option:
                    return self._create_retryable_response(opt, interaction_id, group_names)

        if user_input.lower() in shortcut_map:
            opt = shortcut_map[user_input.lower()]
            return self._create_retryable_response(opt, interaction_id, group_names)

        try:
            num = int(user_input)
            if num in number_map:
                opt = number_map[num]
                return self._create_retryable_response(opt, interaction_id, group_names)
        except ValueError:
            pass

        return None

    def _create_retryable_response(
        self,
        opt: dict,
        interaction_id: str,
        group_names: List[str] = None
    ) -> 'InteractionResponse':
        """Create an InteractionResponse based on retryable option."""
        from contracts import InteractionResponse

        mode = opt.get('mode', 'continue')
        opt_id = opt.get('id', '')

        if mode == 'continue':
            return InteractionResponse(
                interaction_id=interaction_id,
                value="accepted"
            )

        elif mode == 'retry':
            feedback_config = opt.get('feedback', {})
            feedback = ""

            if feedback_config.get('enabled', False):
                feedback = self._collect_retryable_feedback(feedback_config, group_names)

            retry_groups = group_names if group_names else []

            return InteractionResponse(
                interaction_id=interaction_id,
                retry_requested=True,
                retry_feedback=feedback,
                retry_groups=retry_groups
            )

        elif mode == 'jump':
            target = opt.get('target_module') or opt.get('target_step') or opt_id
            return InteractionResponse(
                interaction_id=interaction_id,
                jump_back_requested=True,
                jump_back_target=target
            )

        return InteractionResponse(
            interaction_id=interaction_id,
            value="accepted"
        )

    def _collect_retryable_feedback(
        self,
        feedback_config: dict,
        group_names: List[str] = None
    ) -> str:
        """Collect feedback based on feedback config."""
        if not feedback_config.get('enabled', False):
            return ""

        prompt_text = feedback_config.get('prompt', 'Enter your feedback:')
        default_message = feedback_config.get('default_message', '')
        per_group = feedback_config.get('per_group', False)
        single_feedback_for_all = feedback_config.get('single_feedback_for_all', True)

        self._log("")
        self._log("-" * 60)
        self._log("Feedback Options:")
        self._log(f"  {Colors.YELLOW}1.{Colors.RESET} Provide feedback")
        self._log(f"  {Colors.DIM}Enter - Continue without feedback{Colors.RESET}")
        self._log("-" * 60)

        choice = self._prompt("> ").strip()

        if choice != "1":
            if default_message:
                self._log(f"{Colors.DIM}Using default feedback...{Colors.RESET}")
            return default_message

        if per_group and group_names and not single_feedback_for_all:
            collected = {}
            for group in group_names:
                self._log("")
                self._log(f"Enter feedback for {group.upper()}:")
                self._log(f"{Colors.DIM}(Press Escape+Enter or Ctrl+D when done, or Enter to skip){Colors.RESET}")

                feedback = self._get_multiline_input()
                if feedback:
                    collected[group] = feedback
                    self._log(f"{Colors.GREEN}Feedback recorded for {group.upper()}{Colors.RESET}")

            if collected:
                return "\n".join([f"[{g}]: {fb}" for g, fb in collected.items()])
            return default_message
        else:
            self._log("")
            self._log(prompt_text)
            self._log(f"{Colors.DIM}(Press Escape+Enter or Ctrl+D when done){Colors.RESET}")
            self._log("")

            feedback = self._get_multiline_input()

            if feedback:
                self._log(f"{Colors.GREEN}Feedback recorded{Colors.RESET}")
                return feedback

            if default_message:
                self._log(f"{Colors.DIM}Using default feedback...{Colors.RESET}")
            return default_message

    def _get_retry_feedback(self) -> str:
        """Show retry feedback options and collect feedback if requested."""
        self._log("")
        self._log("-" * 60)
        self._log("Retry Options:")
        self._log(f"  {Colors.YELLOW}1.{Colors.RESET} Provide feedback")
        self._log(f"  {Colors.DIM}Enter - Continue without feedback{Colors.RESET}")
        self._log("-" * 60)

        choice = self._prompt("> ").strip()

        if choice == "1":
            self._log("")
            self._log("Enter your feedback (what you'd like different):")
            self._log(f"{Colors.DIM}(Press Escape+Enter or Ctrl+D when done){Colors.RESET}")
            self._log("")

            feedback = self._get_multiline_input()

            if feedback:
                self._log(f"{Colors.GREEN}Feedback recorded{Colors.RESET}")
                return feedback
            else:
                self._log(f"{Colors.DIM}No feedback provided, server will use workflow default{Colors.RESET}")
                return ""
        else:
            self._log(f"{Colors.DIM}Retrying with workflow default feedback...{Colors.RESET}")
            return ""
