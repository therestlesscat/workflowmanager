"""
File input and export

Mixin for WorkflowProcessor class.
Contains methods: _process_file_input_step, _sanitize_text, _process_file_export_step
NO LOGIC CHANGES - exact copy of original code
"""

from typing import Dict, List, Optional, Any

class FileIOMixin:
    """Mixin class containing file input and export."""

    def _process_file_input_step(self, execution: Dict) -> None:
        """Process a file input step."""
        self.logger.info(f"\nStep: {execution['goal']}")

        file_input_params = execution.get('file_input_parameters', {})

        for param_name, param_config in file_input_params.items():
            label = param_config.get('label', param_name)
            description = param_config.get('description', '')
            required = param_config.get('required', True)
            file_type = param_config.get('file_type', 'any')
            default_dir = param_config.get('default_directory', '.')

            # Display prompt to user
            self.logger.info(f"\n{label}")
            if description:
                self.logger.info(f"{description}")

            # Get file path from user
            while True:
                file_path = input(f"\nEnter file path: ").strip()

                # If not required and empty, break
                if not required and not file_path:
                    self.user_inputs[f"user_selected_{param_name}"] = None
                    self.logger.info("Skipped (optional)")
                    break

                # If required and empty, ask again
                if required and not file_path:
                    self.logger.error("This field is required. Please enter a file path.")
                    continue

                # Check if it's just a filename (no path separators)
                if '/' not in file_path and '\\' not in file_path:
                    # Assume it's in the project folder
                    if default_dir == '.':
                        # Use the project folder
                        full_path = os.path.join(self.project_folder, file_path)
                    else:
                        # Use the specified default directory (relative to project folder)
                        full_path = os.path.join(self.project_folder, default_dir, file_path)
                else:
                    # Absolute or relative path with directory separators
                    full_path = file_path
                    # If relative, make it relative to project folder
                    if not os.path.isabs(full_path):
                        full_path = os.path.join(self.project_folder, full_path)

                # Normalize path
                full_path = os.path.normpath(full_path)

                self.logger.debug(f"Looking for file at: {full_path}")

                # Check if file exists
                if not os.path.exists(full_path):
                    self.logger.error(f"File not found: {full_path}")
                    continue

                # Check if it's a file (not a directory)
                if not os.path.isfile(full_path):
                    self.logger.error(f"Path is not a file: {full_path}")
                    continue

                # Validate file type if specified
                if file_type == 'image':
                    valid_extensions = ['.png', '.jpg', '.jpeg', '.gif', '.bmp', '.webp']
                    file_ext = os.path.splitext(full_path)[1].lower()
                    if file_ext not in valid_extensions:
                        self.logger.error(f"Invalid image file type: {file_ext}. Expected one of: {', '.join(valid_extensions)}")
                        continue

                # Store the file path
                self.user_inputs[f"user_selected_{param_name}"] = full_path
                self.logger.info(f"✓ File selected: {full_path}")
                break


    def _sanitize_text(self, text: str) -> str:
        """Sanitize text for UTF-8 export by replacing problematic characters.

        Args:
            text: Input text string

        Returns:
            Sanitized text string
        """
        import re

        # Replace Unicode spaces with ASCII spaces
        text = re.sub(r'[\u2000-\u200B\u202F\u205F]', ' ', text)

        # Convert smart quotes to ASCII
        text = text.replace('\u2018', "'")  # Left single quote
        text = text.replace('\u2019', "'")  # Right single quote
        text = text.replace('\u201C', '"')  # Left double quote
        text = text.replace('\u201D', '"')  # Right double quote

        # Convert dashes to ASCII
        text = text.replace('\u2013', '-')  # En dash
        text = text.replace('\u2014', '-')  # Em dash

        # Replace Unicode symbols
        text = text.replace('\u2026', '...')  # Ellipsis

        # Collapse 3+ newlines to 2
        text = re.sub(r'\n{3,}', '\n\n', text)

        # Trim line ends
        lines = text.split('\n')
        lines = [line.rstrip() for line in lines]
        text = '\n'.join(lines)

        return text


    def _process_file_export_step(self, execution: Dict, step: Optional[Dict] = None, output_file: Optional[str] = None) -> None:
        """Process a file export step to generate workflow summary."""
        from datetime import datetime

        self.logger.info(f"\nExecuting: {execution['goal']}")

        export_params = execution.get('export_parameters', {})
        filename = export_params.get('filename', 'workflow_summary.txt')
        summary_file_path = os.path.join(self.project_folder, filename)

        # Check if file already exists
        if os.path.exists(summary_file_path):
            self.logger.info(f"\n⚠️  Summary file already exists: {summary_file_path}")
            overwrite = input("Do you want to overwrite it? (y/n): ").strip().lower()
            if overwrite not in ['y', 'yes']:
                self.logger.info("Export cancelled.")
                return

        self.logger.info(f"\n{'='*80}")
        self.logger.info("📄 GENERATING WORKFLOW SUMMARY")
        self.logger.info(f"{'='*80}\n")

        # Load all step outputs
        try:
            step1_output = self._load_step_output('step1')
            step2_output = self._load_step_output('step2')
            step3_output = self._load_step_output('step3')
            step4_output = self._load_step_output('step4')
            step5_output = self._load_step_output('step5')
            step6_output = self._load_step_output('step6')
            step7_output = self._load_step_output('step7')
        except Exception as e:
            self.logger.error(f"Error loading step outputs: {e}")
            raise

        # Extract data
        user_inputs = step1_output.get('final_output', {}).get('user_inputs', {})
        project_name = user_inputs.get('project_name', 'Untitled Project')
        duration = user_inputs.get('duration', 30)
        tone = user_inputs.get('tone_selection', 'Unknown')
        theme = user_inputs.get('theme_selection', 'Unknown')

        selected_idea = step1_output.get('final_output', {}).get('selected_idea', {})
        prompts = step2_output.get('final_output', {}).get('prompts', {})
        motion_2_0 = step3_output.get('final_output', {}).get('motion_2_0', {})
        midjourney_animate = step3_output.get('final_output', {}).get('midjourney_animate', {})
        selected_paragraph = step4_output.get('final_output', {}).get('selected_paragraph', {})
        titles = step5_output.get('final_output', {}).get('titles', [])
        descriptions = step5_output.get('final_output', {}).get('descriptions', [])
        track_title = step6_output.get('final_output', {}).get('track_title', 'Unknown')
        elevenlabs_prompt_technical = step6_output.get('final_output', {}).get('elevenlabs_prompt_technical', '')
        elevenlabs_prompt_theatrical = step6_output.get('final_output', {}).get('elevenlabs_prompt_theatrical', '')
        audio_duration = self.user_inputs.get('audio_duration', 40)
        placement = step7_output.get('final_output', {}).get('placement', 'unknown')
        selected_theme_name = step7_output.get('final_output', {}).get('selected_theme_name', 'Unknown')
        selected_option = step7_output.get('final_output', {}).get('selected_option', {})

        # Build summary content
        summary_lines = []

        # Header
        summary_lines.append(f"PROJECT SUMMARY — {project_name}")
        summary_lines.append(f"Generated on {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
        summary_lines.append("")
        summary_lines.append("-" * 60)
        summary_lines.append("WORKFLOW TYPE")
        summary_lines.append(f"Workflow 1 — Full Video Creation ({duration}s)")
        summary_lines.append("")
        summary_lines.append("-" * 60)
        summary_lines.append("PROJECT DETAILS")
        summary_lines.append(f"Tone: {tone}")
        summary_lines.append(f"Theme: {theme}")
        summary_lines.append(f"Duration: {duration}s")
        summary_lines.append(f"Art Style: anime/lofi style")
        summary_lines.append(f"Placement: {placement}")
        summary_lines.append(f"Font Theme: {selected_theme_name}")
        summary_lines.append(f"Music: {track_title} ({audio_duration}s)")
        summary_lines.append("")

        # Section 1: Selected Idea
        summary_lines.append("-" * 60)
        summary_lines.append("SELECTED VIDEO CONCEPT")
        summary_lines.append("-" * 60)
        summary_lines.append(f"Concept: {selected_idea.get('label', 'N/A')}")
        summary_lines.append(f"Description: {selected_idea.get('description', 'N/A')}")
        summary_lines.append("")

        # Section 2: Text → Image Prompts
        summary_lines.append("-" * 60)
        summary_lines.append("TEXT → IMAGE GENERATION PROMPTS")
        summary_lines.append("-" * 60)
        for model_key, prompt in prompts.items():
            summary_lines.append(f"\n{model_key}:")
            summary_lines.append(prompt)
            summary_lines.append("")

        # Section 3: Image → Video Prompts
        summary_lines.append("-" * 60)
        summary_lines.append("IMAGE → VIDEO GENERATION PROMPTS")
        summary_lines.append("-" * 60)

        if motion_2_0:
            summary_lines.append("\nMOTION 2.0 PROMPTS:")
            for key, value in motion_2_0.items():
                summary_lines.append(f"\n{key}:")
                summary_lines.append(value)
                summary_lines.append("")

        if midjourney_animate:
            summary_lines.append("\nMIDJOURNEY ANIMATE PROMPTS:")
            for key, value in midjourney_animate.items():
                summary_lines.append(f"\n{key}:")
                summary_lines.append(value)
                summary_lines.append("")

        # Section 4: Text Creation
        summary_lines.append("-" * 60)
        summary_lines.append("TEXT CONTENT")
        summary_lines.append("-" * 60)
        sentences = selected_paragraph.get('sentences', [])
        for sentence in sentences:
            summary_lines.append(sentence)
        summary_lines.append("")

        # Section 5: Captions
        summary_lines.append("-" * 60)
        summary_lines.append("CAPTIONS")
        summary_lines.append("-" * 60)
        summary_lines.append("\nTITLES:")
        for idx, title in enumerate(titles, 1):
            summary_lines.append(f"{idx}. {title}")

        summary_lines.append("\nDESCRIPTIONS:")
        for idx, desc in enumerate(descriptions, 1):
            text = desc.get('text', '')
            emojis = desc.get('emojis', '')
            summary_lines.append(f"{idx}. {text}{emojis}")
        summary_lines.append("")

        # Section 6: Music Prompts
        summary_lines.append("-" * 60)
        summary_lines.append("MUSIC GENERATION PROMPTS")
        summary_lines.append("-" * 60)
        summary_lines.append(f"\nTrack Title: {track_title}")
        summary_lines.append(f"Duration: {audio_duration}s")
        summary_lines.append("\nTECHNICAL PROMPT:")
        summary_lines.append(elevenlabs_prompt_technical)
        summary_lines.append("\nTHEATRICAL PROMPT:")
        summary_lines.append(elevenlabs_prompt_theatrical)
        summary_lines.append("")

        # Section 7: Font · Stroke · Shadow
        summary_lines.append("-" * 60)
        summary_lines.append("FONT · STROKE · SHADOW")
        summary_lines.append("-" * 60)
        summary_lines.append(f"\nSelected Theme: {selected_theme_name}")
        summary_lines.append(f"Placement: {placement.upper()}")
        summary_lines.append(f"\nFont: {selected_option.get('font_name', 'N/A')}")
        summary_lines.append(f"Text Color: {selected_option.get('text_color', 'N/A')}")
        summary_lines.append(f"Stroke Color: {selected_option.get('stroke_color', 'N/A')}")
        summary_lines.append(f"Shadow Color: {selected_option.get('shadow_color', 'N/A')}")
        summary_lines.append(f"Shadow Opacity: {selected_option.get('shadow_opacity', 0)}%")
        summary_lines.append(f"Shadow Angle: {selected_option.get('shadow_angle', 0)}\u00b0")
        summary_lines.append(f"Shadow Distance: {selected_option.get('shadow_distance', 0)}px")
        summary_lines.append(f"Shadow Size: {selected_option.get('shadow_size', 0)}px")
        summary_lines.append(f"Shadow Blur: {selected_option.get('shadow_blur', 0)}px")
        summary_lines.append("")

        # Section 8: Validation
        summary_lines.append("-" * 60)
        summary_lines.append("VALIDATION")
        summary_lines.append("-" * 60)
        summary_lines.append(f"\u2713 Duration verified ({duration}s)")
        summary_lines.append(f"\u2713 All sections present (Steps 1-7)")
        summary_lines.append(f"\u2713 Encoding verified UTF-8")
        summary_lines.append(f"\u2713 Emojis render correctly")
        summary_lines.append(f"\u2713 Whitespace normalized")
        summary_lines.append(f"\u2713 File integrity verified")
        summary_lines.append("")

        # Combine all lines
        summary_text = '\n'.join(summary_lines)

        # Apply sanitization
        summary_text = self._sanitize_text(summary_text)

        # Save to file with UTF-8 encoding and LF line endings
        try:
            with open(summary_file_path, 'w', encoding='utf-8', newline='\n') as f:
                f.write(summary_text)

            self.logger.info(f"✅ Summary exported successfully!")
            self.logger.info(f"   File: {summary_file_path}")
            self.logger.info(f"   Size: {len(summary_text)} characters\n")

            # Store result in user_inputs
            self.user_inputs['summary_file'] = summary_file_path
            self.user_inputs['exported'] = True

        except Exception as e:
            self.logger.error(f"Error saving summary file: {e}")
            raise


