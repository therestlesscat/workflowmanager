"""
TUI Color Utilities

ANSI escape codes for terminal colors and color conversion utilities.
"""

from contracts import MessageLevel


class Colors:
    """ANSI escape codes for terminal colors"""
    RESET = '\033[0m'
    BOLD = '\033[1m'
    DIM = '\033[2m'

    # Foreground colors
    BLACK = '\033[30m'
    RED = '\033[31m'
    GREEN = '\033[32m'
    YELLOW = '\033[33m'
    BLUE = '\033[34m'
    MAGENTA = '\033[35m'
    CYAN = '\033[36m'
    WHITE = '\033[37m'
    GRAY = '\033[90m'

    # Bright colors
    BRIGHT_RED = '\033[91m'
    BRIGHT_GREEN = '\033[92m'
    BRIGHT_YELLOW = '\033[93m'
    BRIGHT_BLUE = '\033[94m'
    BRIGHT_MAGENTA = '\033[95m'
    BRIGHT_CYAN = '\033[96m'
    BRIGHT_WHITE = '\033[97m'


# Map MessageLevel to colors
LEVEL_COLORS = {
    MessageLevel.DEBUG: Colors.GRAY,
    MessageLevel.INFO: Colors.RESET,
    MessageLevel.SUCCESS: Colors.GREEN,
    MessageLevel.WARNING: Colors.YELLOW,
    MessageLevel.ERROR: Colors.RED,
    MessageLevel.HEADER: Colors.BOLD + Colors.CYAN,
    MessageLevel.MUTED: Colors.DIM,
}


def hex_to_ansi_fg(hex_color: str) -> str:
    """Convert HEX color to ANSI foreground color code"""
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


def hex_to_ansi_swatch(hex_color: str) -> str:
    """Convert HEX color to ANSI colored block for terminal display"""
    if not hex_color:
        return "   "
    try:
        hex_color = hex_color.lstrip('#')
        r = int(hex_color[0:2], 16)
        g = int(hex_color[2:4], 16)
        b = int(hex_color[4:6], 16)
        # Use background color escape code with a space block
        return f"\033[48;2;{r};{g};{b}m   \033[0m"
    except (ValueError, IndexError):
        return "   "
