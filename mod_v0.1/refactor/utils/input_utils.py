"""
User input utilities including keyboard listener and multiline input.

Copied from workflow_processor.py:480-506, 1575-1603
"""

import threading
from pynput import keyboard


# Copied from workflow_processor.py:480-506
def start_keyboard_listener(cancel_event: threading.Event, logger=None) -> keyboard.Listener:
    """
    Start a background keyboard listener for Ctrl+Q cancellation.

    Args:
        cancel_event: Threading event to set when Ctrl+Q is pressed
        logger: Optional logger instance

    Returns:
        The keyboard listener instance
    """
    ctrl_pressed = {'state': False}  # Use dict to avoid closure issues

    def on_press(key):
        try:
            if key == keyboard.Key.ctrl_l or key == keyboard.Key.ctrl_r:
                ctrl_pressed['state'] = True
            elif hasattr(key, 'char') and key.char == 'q' and ctrl_pressed['state']:
                if not cancel_event.is_set():
                    cancel_event.set()
                    print("\n\n" + "="*80)
                    print("⚠️  Workflow cancellation requested (Ctrl+Q)")
                    print("="*80)
        except AttributeError:
            pass

    def on_release(key):
        if key == keyboard.Key.ctrl_l or key == keyboard.Key.ctrl_r:
            ctrl_pressed['state'] = False

    listener = keyboard.Listener(on_press=on_press, on_release=on_release)
    listener.daemon = True
    listener.start()

    if logger:
        logger.info("💡 Press Ctrl+Q to cancel the workflow at any time")

    return listener


# Copied from workflow_processor.py:1575-1603
def get_multiline_input(prompt: str) -> str:
    """
    Get multiline input from user. User presses Enter on an empty line to submit.

    Args:
        prompt: The prompt to display to the user

    Returns:
        The complete multiline input as a single string
    """
    print(prompt)
    print("(Press Enter on an empty line to submit)")
    print()

    lines = []
    while True:
        line = input("> ")
        if line == "":
            # Empty line submitted
            if len(lines) == 0:
                # First line is empty - return empty string (cancel)
                return ""
            else:
                # Have content, submit it
                break
        else:
            # Non-empty line, add it
            lines.append(line)

    return "\n".join(lines)
