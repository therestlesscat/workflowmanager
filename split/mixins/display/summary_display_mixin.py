"""
Step summary display

Mixin for WorkflowProcessor class.
Contains methods: _display_step_summary
NO LOGIC CHANGES - exact copy of original code
"""

from typing import Dict, List, Optional, Any

class SummaryDisplayMixin:
    """Mixin class containing step summary display."""

    def _display_step_summary(self, step_id: str, step_output: Dict) -> None:
        """Display a detailed summary of a completed step when loading from file.

        Args:
            step_id: The step ID
            step_output: The loaded step output data
        """
        if not step_output or 'final_output' not in step_output:
            return

        final_output = step_output['final_output']

        try:
            if step_id == 'step1':
                # Show user inputs and selected idea
                user_inputs = final_output.get('user_inputs', {})
                selected_idea = final_output.get('selected_idea', {})

                self.logger.info("📋 Step 1 Summary:")
                self.logger.info(f"   Project: {user_inputs.get('project_name', 'N/A')}")
                self.logger.info(f"   Duration: {user_inputs.get('duration', 'N/A')}s")
                self.logger.info(f"   Tone: {user_inputs.get('tone_selection', 'N/A')}")
                self.logger.info(f"   Theme: {user_inputs.get('theme_selection', 'N/A')}")
                if selected_idea:
                    self.logger.info(f"\n   Selected Concept: {selected_idea.get('label', 'N/A')}")
                    self.logger.info(f"   Description: {selected_idea.get('description', 'N/A')}")
                self.logger.info("")

            elif step_id == 'step2':
                # Show all prompts in full
                prompts = final_output.get('prompts', {})
                self.logger.info("📋 Step 2 Summary - Image Generation Prompts:")
                self.logger.info("")
                for model_key, prompt in prompts.items():
                    self.logger.info(f"   {model_key}:")
                    self.logger.info(f"   {prompt}")
                    self.logger.info("")

            elif step_id == 'step3':
                # Show all video prompts in full
                image_path = final_output.get('image_path', 'N/A')
                motion_2_0 = final_output.get('motion_2_0', {})
                midjourney = final_output.get('midjourney_animate', {})

                self.logger.info("📋 Step 3 Summary:")
                self.logger.info(f"   Image: {os.path.basename(image_path)}")
                self.logger.info("")

                if motion_2_0:
                    self.logger.info("   MOTION 2.0 PROMPTS:")
                    self.logger.info("")
                    for key, value in motion_2_0.items():
                        char_count = len(value) if isinstance(value, str) else 0
                        self.logger.info(f"   {key}: ({char_count} chars)")
                        self.logger.info(f"   {value}")
                        self.logger.info("")

                if midjourney:
                    self.logger.info("   MIDJOURNEY ANIMATE PROMPTS:")
                    self.logger.info("")
                    for key, value in midjourney.items():
                        char_count = len(value) if isinstance(value, str) else 0
                        self.logger.info(f"   {key}: ({char_count} chars)")
                        self.logger.info(f"   {value}")
                        self.logger.info("")

            elif step_id == 'step4':
                # Show full paragraph
                selected_paragraph = final_output.get('selected_paragraph', {})
                sentences = selected_paragraph.get('sentences', [])

                self.logger.info("📋 Step 4 Summary - Selected Text:")
                self.logger.info("")
                for sentence in sentences:
                    self.logger.info(f"   {sentence}")
                self.logger.info("")

            elif step_id == 'step5':
                # Show all titles and descriptions
                titles = final_output.get('titles', [])
                descriptions = final_output.get('descriptions', [])

                self.logger.info("📋 Step 5 Summary - Captions:")
                self.logger.info("")
                self.logger.info("   TITLES:")
                for idx, title in enumerate(titles, 1):
                    char_count = len(title)
                    self.logger.info(f"   {idx}. {title} ({char_count} chars)")

                self.logger.info("")
                self.logger.info("   DESCRIPTIONS:")
                for idx, desc in enumerate(descriptions, 1):
                    text = desc.get('text', '')
                    emojis = desc.get('emojis', '')
                    full_text = f"{text}{emojis}"
                    char_count = len(full_text)
                    self.logger.info(f"   {idx}. {full_text} ({char_count} chars)")
                self.logger.info("")

            elif step_id == 'step6':
                # Show full music prompts
                selected_option_number = final_output.get('selected_option_number', 'N/A')
                selected_option_name = final_output.get('selected_option_name', 'N/A')
                track_title = final_output.get('track_title', 'N/A')
                technical_prompt = final_output.get('elevenlabs_prompt_technical', '')
                theatrical_prompt = final_output.get('elevenlabs_prompt_theatrical', '')

                self.logger.info("📋 Step 6 Summary - Music Generation:")
                self.logger.info(f"   Selected Option: #{selected_option_number} - {selected_option_name}")
                self.logger.info(f"   Track Title: {track_title}")
                self.logger.info("")
                self.logger.info("   TECHNICAL PROMPT:")
                self.logger.info(f"   {technical_prompt}")
                self.logger.info("")
                self.logger.info("   THEATRICAL PROMPT:")
                self.logger.info(f"   {theatrical_prompt}")
                self.logger.info("")

            elif step_id == 'step7':
                # Show color theme selection (summary is already shown by the table display)
                placement = final_output.get('placement', 'N/A')
                selected_combo_number = final_output.get('selected_combo_number', 'N/A')
                selected_theme_name = final_output.get('selected_theme_name', 'N/A')
                selected_option = final_output.get('selected_option', {})

                self.logger.info("📋 Step 7 Summary - Text Overlay Colors:")
                self.logger.info(f"   Placement: {placement.upper()}")
                self.logger.info(f"   Selected: #{selected_combo_number} from {selected_theme_name}")
                self.logger.info(f"   Font: {selected_option.get('font_name', 'N/A')}")
                self.logger.info(f"   Text Color: {selected_option.get('text_color', 'N/A')}")
                self.logger.info(f"   Stroke Color: {selected_option.get('stroke_color', 'N/A')}")
                self.logger.info(f"   Shadow Color: {selected_option.get('shadow_color', 'N/A')}")
                self.logger.info(f"   Shadow: {selected_option.get('shadow_opacity', 0)}% opacity, {selected_option.get('shadow_angle', 0)}°, {selected_option.get('shadow_distance', 0)}px distance, {selected_option.get('shadow_size', 0)}px size, {selected_option.get('shadow_blur', 0)}px blur")
                self.logger.info("")

            elif step_id == 'step8':
                # Show export summary
                summary_file = final_output.get('summary_file', 'N/A')
                exported = final_output.get('exported', False)

                self.logger.info("📋 Step 8 Summary:")
                if exported:
                    self.logger.info(f"   ✓ Summary exported to: {os.path.basename(summary_file)}")
                else:
                    self.logger.info(f"   ⚠️  Export status: Not completed")
                self.logger.info("")

        except Exception as e:
            self.logger.debug(f"Error displaying summary for {step_id}: {e}")
            # Don't fail if summary display has issues


