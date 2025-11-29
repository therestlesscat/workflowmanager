"""
File Input Module - Prompt user for file path with validation and retry
"""

import os
from typing import Dict, Any, List
from engine.module_interface import Module, ModuleInput, ModuleOutput, ModuleExecutionError


class FileInputModule(Module):
    """
    Module for prompting user for a file path with validation.

    Keeps asking until a valid file is provided or user requests jump back.
    Supports relative paths resolved from project folder.

    Inputs:
        - prompt: Prompt message to display
        - extensions: List of allowed file extensions (optional, e.g., [".png", ".jpg"])
        - retry_trigger_keyword: Keyword to trigger retry options (default: "r")
        - retry_options: Dict of retry option descriptions for jump_back

    Outputs:
        - value: The validated file path (absolute)
        - filename: Just the filename without path
        - jump_back_requested: Boolean if jump back was requested
        - jump_back_target: Target option ID if jump back requested
    """

    @property
    def module_id(self) -> str:
        return "user.file_input"

    @property
    def inputs(self) -> List[ModuleInput]:
        return [
            ModuleInput(
                name="prompt",
                type="string",
                required=True,
                description="Prompt message to display"
            ),
            ModuleInput(
                name="extensions",
                type="array",
                required=False,
                default=None,
                description="List of allowed file extensions (e.g., ['.png', '.jpg'])"
            ),
            ModuleInput(
                name="retry_trigger_keyword",
                type="string",
                required=False,
                default="r",
                description="Keyword to trigger retry/jump-back options"
            ),
            ModuleInput(
                name="retry_options",
                type="object",
                required=False,
                default={},
                description="Dict of retry option IDs to descriptions for jump_back"
            )
        ]

    @property
    def outputs(self) -> List[ModuleOutput]:
        return [
            ModuleOutput(
                name="value",
                type="string",
                description="Validated absolute file path"
            ),
            ModuleOutput(
                name="filename",
                type="string",
                description="Just the filename without path"
            ),
            ModuleOutput(
                name="jump_back_requested",
                type="boolean",
                description="Whether jump back was requested"
            ),
            ModuleOutput(
                name="jump_back_target",
                type="string",
                description="Target option ID for jump back"
            )
        ]

    def execute(self, inputs: Dict[str, Any], context) -> Dict[str, Any]:
        """Execute file input with validation loop"""
        prompt = inputs['prompt']
        extensions = self.get_input_value(inputs, 'extensions')
        retry_keyword = self.get_input_value(inputs, 'retry_trigger_keyword')
        retry_options = self.get_input_value(inputs, 'retry_options') or {}

        # Get project folder from context
        project_folder = None
        if hasattr(context, 'services') and context.services:
            project_folder = context.services.get('project_folder')

        while True:
            # Get user input
            if hasattr(context, "router") and context.router:
                user_input = context.router.prompt(f"{prompt}: ").strip()
            else:
                user_input = input(f"{prompt}: ").strip()

            # Check for retry/jump-back keyword
            if user_input.lower() == retry_keyword.lower() and retry_options:
                # Show retry options
                context.logger.info("\nOptions:")
                option_keys = list(retry_options.keys())
                for idx, (key, desc) in enumerate(retry_options.items(), 1):
                    if isinstance(desc, dict):
                        desc = desc.get('description', key)
                    context.logger.info(f"  [{idx}] {desc}")
                context.logger.info(f"  [0] Cancel and continue entering file path")

                if hasattr(context, "router") and context.router:
                    choice = context.router.prompt("Select option: ").strip()
                else:
                    choice = input("Select option: ").strip()

                try:
                    choice_num = int(choice)
                    if choice_num == 0:
                        continue  # Go back to file input
                    if 1 <= choice_num <= len(option_keys):
                        return {
                            "value": "",
                            "filename": "",
                            "jump_back_requested": True,
                            "jump_back_target": option_keys[choice_num - 1]
                        }
                except ValueError:
                    pass
                continue

            if not user_input:
                context.logger.warning("Please enter a file path.")
                continue

            # Resolve file path
            file_path = user_input

            # If relative path, try to resolve from project folder
            if not os.path.isabs(file_path):
                if project_folder:
                    file_path = os.path.join(project_folder, file_path)
                else:
                    file_path = os.path.abspath(file_path)

            # Normalize path
            file_path = os.path.normpath(file_path)

            # Check if file exists
            if not os.path.exists(file_path):
                context.logger.error(f"File not found: {file_path}")
                context.logger.info("Please enter a valid file path or 'r' for retry options.")
                continue

            # Check if it's a file (not directory)
            if not os.path.isfile(file_path):
                context.logger.error(f"Path is not a file: {file_path}")
                continue

            # Check extension if specified
            if extensions:
                _, ext = os.path.splitext(file_path)
                ext_lower = ext.lower()
                allowed_lower = [e.lower() for e in extensions]
                if ext_lower not in allowed_lower:
                    context.logger.error(f"Invalid file type: {ext}")
                    context.logger.info(f"Allowed types: {', '.join(extensions)}")
                    continue

            # Valid file found
            filename = os.path.basename(file_path)
            context.logger.debug(f"Valid file selected: {file_path}")

            return {
                "value": file_path,
                "filename": filename,
                "jump_back_requested": False,
                "jump_back_target": ""
            }
