"""
Display Formatter - Unified output formatting module

Handles all display patterns:
- Header/banner formatting
- Prompt display with character counts
- Section separators
- Pretty-printing structured data

Extracted from common patterns in all step classes.
"""

from typing import Dict, Any, List
import re
import base64
import os


class DisplayFormatter:
    """Provides reusable display formatting utilities."""

    def __init__(self, logger: Any):
        """
        Initialize display formatter.

        Args:
            logger: Logger instance for output
        """
        self.logger = logger

    def print_header(self, title: str, char: str = '=', width: int = 80) -> None:
        """
        Print a header with separator lines.

        Args:
            title: Header title
            char: Character to use for separator
            width: Width of separator line
        """
        self.logger.info(f"\n{char*width}")
        self.logger.info(title)
        self.logger.info(f"{char*width}\n")

    def print_section(self, title: str, char: str = '─', width: int = 80) -> None:
        """
        Print a section header with separator.

        Args:
            title: Section title
            char: Character to use for separator
            width: Width of separator line
        """
        self.logger.info(f"\n{title}")
        self.logger.info(char * width)

    def print_prompts(
        self,
        prompts: Dict[str, str],
        title: str = "PROMPTS",
        show_char_count: bool = True
    ) -> None:
        """
        Display prompts with character counts.

        Pattern used in Steps 2, 3, 6.

        Args:
            prompts: Dict of {prompt_name: prompt_text}
            title: Main title
            show_char_count: If True, show character count for each prompt
        """
        self.print_header(title)

        for key, value in prompts.items():
            # Format key name
            display_name = key.replace('_', ' ').title()

            # Count characters
            char_count = len(value) if isinstance(value, str) else 0

            # Display
            if show_char_count:
                self.logger.info(f"\n{display_name} ({char_count} characters):")
            else:
                self.logger.info(f"\n{display_name}:")

            self.logger.info("─" * 80)
            self.logger.info(value)
            self.logger.info("")

    def print_model_prompts(
        self,
        prompts: Dict[str, str],
        title: str = "MODEL PROMPTS"
    ) -> None:
        """
        Display model-specific prompts (Step 2 pattern).

        Args:
            prompts: Dict of {model_key: prompt_text}
            title: Main title
        """
        self.print_header(title)

        for model_key, prompt_text in prompts.items():
            char_count = len(prompt_text) if isinstance(prompt_text, str) else 0
            self.logger.info(f"\n{model_key} ({char_count} characters):")
            self.logger.info("─" * 80)
            self.logger.info(prompt_text)
            self.logger.info("")

    def print_video_prompts(
        self,
        motion_2_0: Dict[str, str] = None,
        midjourney_animate: Dict[str, str] = None
    ) -> None:
        """
        Display video prompts (Step 3 pattern).

        Args:
            motion_2_0: Motion 2.0 prompts dict
            midjourney_animate: Midjourney Animate prompts dict
        """
        if motion_2_0:
            self.print_section("📹 MOTION 2.0 PROMPTS")
            for key, value in motion_2_0.items():
                char_count = len(value) if isinstance(value, str) else 0
                display_name = key.replace('_', ' ').title()
                self.logger.info(f"\n{display_name} ({char_count} characters):")
                self.logger.info("─" * 80)
                self.logger.info(value)

        if midjourney_animate:
            self.print_section("🎬 MIDJOURNEY ANIMATE PROMPTS")
            for key, value in midjourney_animate.items():
                char_count = len(value) if isinstance(value, str) else 0
                display_name = key.replace('_', ' ').title()
                self.logger.info(f"\n{display_name} ({char_count} characters):")
                self.logger.info("─" * 80)
                self.logger.info(value)

    def print_music_prompts(
        self,
        track_title: str,
        technical: str,
        theatrical: str
    ) -> None:
        """
        Display music prompts (Step 6 pattern).

        Args:
            track_title: Track title
            technical: Technical prompt
            theatrical: Theatrical prompt
        """
        self.print_header("🎵 ELEVENLABS MUSIC PROMPT (TECHNICAL)")
        self.logger.info(f"**ElevenLabs Prompt — \"{track_title}\"**\n")
        self.logger.info("```text")
        self.logger.info(technical)
        self.logger.info("```\n")

        self.print_header("🎵 ELEVENLABS MUSIC PROMPT (THEATRICAL/CINEMATIC)")
        self.logger.info("```text")
        self.logger.info(theatrical)
        self.logger.info("```\n")

    def print_options_list(
        self,
        options: List[Dict],
        title: str = "OPTIONS",
        name_key: str = 'name',
        description_key: str = 'description',
        max_items: int = None
    ) -> None:
        """
        Display a list of options (Steps 5, 6 pattern).

        Args:
            options: List of option dicts
            title: Main title
            name_key: Key for option name
            description_key: Key for option description
            max_items: Optional limit on number of items to show
        """
        self.print_header(title)

        display_options = options[:max_items] if max_items else options

        for idx, option in enumerate(display_options, 1):
            name = option.get(name_key, '')
            description = option.get(description_key, '')

            self.logger.info(f"\n{idx}. {name}")
            if description:
                # Indent description
                for line in description.split('\n'):
                    self.logger.info(f"   {line}")

    def print_summary(self, items: Dict[str, Any], title: str = "SUMMARY") -> None:
        """
        Display a summary of key-value pairs.

        Args:
            items: Dict of {label: value}
            title: Summary title
        """
        self.print_header(title)

        for label, value in items.items():
            if isinstance(value, (list, dict)):
                self.logger.info(f"{label}: {len(value)} items")
            else:
                self.logger.info(f"{label}: {value}")

    def print_preview_list(
        self,
        items: List[str],
        title: str,
        preview_length: int = 100,
        numbered: bool = True
    ) -> None:
        """
        Display a list of text items with preview truncation.

        Args:
            items: List of text items
            title: Section title
            preview_length: Number of characters to show
            numbered: If True, show numbers
        """
        self.print_section(title)

        for idx, text in enumerate(items, 1):
            preview = text[:preview_length] + "..." if len(text) > preview_length else text
            if numbered:
                self.logger.info(f"{idx}. {preview}")
            else:
                self.logger.info(f"- {preview}")

    def print_separator(self, char: str = '─', width: int = 80) -> None:
        """Print a simple separator line."""
        self.logger.info(char * width)

    def print_success(self, message: str) -> None:
        """Print a success message."""
        self.logger.info(f"\n✓ {message}")

    def print_warning(self, message: str) -> None:
        """Print a warning message."""
        self.logger.warning(f"⚠️  {message}")

    def print_error(self, message: str) -> None:
        """Print an error message."""
        self.logger.error(f"❌ {message}")

    def encode_image_to_base64(self, image_path: str) -> tuple:
        """
        Encode an image file to base64 string and determine its format.

        Args:
            image_path: Path to the image file

        Returns:
            tuple: (base64_string, image_format) e.g., ("iVBORw0KG...", "png")

        Raises:
            FileNotFoundError: If image file doesn't exist
            Exception: On encoding errors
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
        except FileNotFoundError:
            if self.logger:
                self.logger.error(f"Image file not found: {image_path}")
            raise
        except Exception as e:
            if self.logger:
                self.logger.error(f"Error encoding image {image_path}: {str(e)}")
            raise

    def hex_to_ansi_swatch(self, hex_color: str) -> str:
        """
        Convert HEX color to ANSI colored block for terminal display.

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
            # Format: [48;2;R;G;Bm for background color
            ansi_color = f"[48;2;{r};{g};{b}m"
            reset = "[0m"

            # Return colored block (two spaces for better visibility)
            return f"{ansi_color}  {reset}"
        except Exception:
            # If conversion fails, return empty string
            return "  "

    def strip_ansi_codes(self, text: str) -> str:
        """
        Remove ANSI escape codes from a string.

        Args:
            text: String that may contain ANSI codes

        Returns:
            String with ANSI codes removed
        """
        import re
        ansi_escape = re.compile(r'(?:[@-Z\-_]|\[[0-?]*[ -/]*[@-~])')
        return ansi_escape.sub('', text)

    def pad_with_ansi(self, text: str, width: int) -> str:
        """
        Pad a string to a specific width, accounting for ANSI codes.

        Args:
            text: String that may contain ANSI codes
            width: Desired visual width

        Returns:
            Padded string maintaining ANSI codes
        """
        visual_length = len(self.strip_ansi_codes(text))
        padding_needed = width - visual_length
        if padding_needed > 0:
            return text + (' ' * padding_needed)
        return text

