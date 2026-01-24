"""
FileInputStrategy - Handles file input interactions.

Reads files from the local filesystem and converts them to base64 data URLs
for sending to the server (since server cannot access client filesystem).
"""

import base64
import os
from contracts import InteractionRequest, InteractionResponse
from .base import InteractionStrategy
from ui.tui.colors import Colors


# Supported image MIME types
IMAGE_MIME_TYPES = {
    '.png': 'image/png',
    '.jpg': 'image/jpeg',
    '.jpeg': 'image/jpeg',
    '.gif': 'image/gif',
    '.webp': 'image/webp',
    '.bmp': 'image/bmp',
}


class FileInputStrategy(InteractionStrategy):
    """Strategy for handling file input interactions."""

    def _resolve_file_path(self, user_input: str) -> str:
        """
        Resolve file path - check absolute first, then project folder.

        Args:
            user_input: The user's input (absolute or relative path)

        Returns:
            Resolved absolute path if file exists, None otherwise
        """
        # Expand user home directory (~)
        expanded = os.path.expanduser(user_input)

        # Check if absolute path
        if os.path.isabs(expanded):
            if os.path.isfile(expanded):
                return expanded
            return None

        # Check in project folder if available
        project_folder = getattr(self.handler, 'project_folder', None)
        if project_folder:
            project_path = os.path.join(project_folder, expanded)
            if os.path.isfile(project_path):
                return os.path.abspath(project_path)

        return None

    def _read_file_as_base64_url(self, file_path: str) -> str:
        """
        Read a file and convert it to a base64 data URL.

        Args:
            file_path: Absolute path to the file

        Returns:
            Data URL string (e.g., "data:image/png;base64,...")

        Raises:
            ValueError: If file type is not supported
        """
        ext = os.path.splitext(file_path)[1].lower()
        mime_type = IMAGE_MIME_TYPES.get(ext)

        if not mime_type:
            supported = ', '.join(IMAGE_MIME_TYPES.keys())
            raise ValueError(f"Unsupported file type '{ext}'. Supported: {supported}")

        with open(file_path, 'rb') as f:
            file_data = f.read()

        base64_data = base64.b64encode(file_data).decode('utf-8')
        return f"data:{mime_type};base64,{base64_data}"

    def handle(self, request: InteractionRequest) -> InteractionResponse:
        """Handle file input interaction."""
        try:
            # Display title and extensions info from display_data
            self._log("")
            title = request.title or "Enter file path"
            self._log(f"{title}")

            # Show extensions from display_data if available
            display_data = request.display_data or {}
            extensions = display_data.get('extensions')
            if extensions:
                ext_str = ", ".join(extensions)
                self._log(f"{Colors.DIM}Accepted: {ext_str}{Colors.RESET}")
            self._log("")

            # Show extra options (jump back)
            if request.extra_options:
                for i, opt in enumerate(request.extra_options, 1):
                    self._log(f"  {i}. {opt.label}")
                self._log("")

            # Get file path input
            prompt_text = title
            while True:
                user_input = self._prompt(f"{prompt_text}: ")

                if not user_input:
                    self._log_warning("Please enter a file path.")
                    continue

                # Check if input matches an extra option number
                if request.extra_options:
                    try:
                        sel = int(user_input)
                        if 1 <= sel <= len(request.extra_options):
                            opt = request.extra_options[sel - 1]
                            return InteractionResponse(
                                interaction_id=request.interaction_id,
                                selected_options=[{
                                    "id": opt.id,
                                    "label": opt.label,
                                    "metadata": opt.metadata
                                }]
                            )
                    except ValueError:
                        pass  # Not a number, treat as file path

                # Resolve the file path
                resolved_path = self._resolve_file_path(user_input)

                if not resolved_path:
                    project_folder = getattr(self.handler, 'project_folder', None)
                    if project_folder:
                        self._log_warning(
                            f"File not found. Checked:\n"
                            f"  - {os.path.expanduser(user_input)}\n"
                            f"  - {os.path.join(project_folder, user_input)}"
                        )
                    else:
                        self._log_warning(f"File not found: {os.path.expanduser(user_input)}")
                    continue

                # Read file and convert to base64 data URL
                try:
                    data_url = self._read_file_as_base64_url(resolved_path)
                    self._log(f"{Colors.DIM}Read file: {resolved_path}{Colors.RESET}")

                    return InteractionResponse(
                        interaction_id=request.interaction_id,
                        value=data_url
                    )
                except ValueError as e:
                    self._log_warning(str(e))
                    continue
                except IOError as e:
                    self._log_warning(f"Error reading file: {e}")
                    continue

        except (KeyboardInterrupt, EOFError):
            return InteractionResponse(
                interaction_id=request.interaction_id,
                cancelled=True
            )
