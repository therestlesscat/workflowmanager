"""
Image encoding, color display utilities

Mixin for WorkflowProcessor class.
Contains methods: _encode_image_to_base64, _hex_to_ansi_swatch, _strip_ansi_codes, _pad_with_ansi
NO LOGIC CHANGES - exact copy of original code
"""

from typing import Dict, List, Optional, Any

class FormattingMixin:
    """Mixin class containing image encoding, color display utilities."""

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


