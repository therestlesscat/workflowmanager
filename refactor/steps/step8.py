"""
Step 8: Workflow Summary Export (REFACTORED)

Compiles all workflow results into a comprehensive text summary file.

Original: workflow_processor.py:3371-3586
"""

from typing import Dict
import os
from datetime import datetime
from .base_step import BaseStep


class Step8(BaseStep):
    """Step 8: Workflow Summary Export."""

    def execute(self) -> bool:
        """
        Execute Step 8: Export workflow summary to text file.

        Returns:
            bool: True if step completed successfully
        """
        self.logger.info(f"\n{'='*80}")
        self.logger.info(f"STEP 8: WORKFLOW SUMMARY EXPORT")
        self.logger.info(f"{'='*80}\n")

        # Get export parameters from execution config
        execution = self.step_config['execution'][0]
        export_params = execution.get('export_parameters', {})

        filename = export_params.get('filename', 'workflow_summary.txt')
        save_location = export_params.get('save_location', 'project_folder')

        # Determine save path
        if save_location == 'project_folder':
            # project_folder is parent of ws_folder
            save_path = os.path.join(os.path.dirname(self.ws_folder), filename)
        else:
            save_path = os.path.join(self.ws_folder, filename)

        # Build summary content
        summary_content = self._build_summary_content()

        # Write to file
        try:
            with open(save_path, 'w', encoding='utf-8') as f:
                f.write(summary_content)

            self.logger.info(f"✓ Workflow summary exported to: {save_path}")
            self.logger.info(f"  File size: {os.path.getsize(save_path)} bytes\n")

            # Store results
            self.user_inputs['summary_file'] = save_path
            self.user_inputs['exported'] = True

        except Exception as e:
            self.logger.error(f"Failed to export summary: {e}")
            self.user_inputs['summary_file'] = ''
            self.user_inputs['exported'] = False
            raise

        # Save step output
        step_output = self.construct_step_output()
        self.save_step_output(step_output, clear_cache=True)

        return True

    def _build_summary_content(self) -> str:
        """Build comprehensive workflow summary from all step outputs."""
        lines = []

        # Header
        lines.append("="*80)
        lines.append("WORKFLOW SUMMARY")
        lines.append("="*80)
        lines.append(f"Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
        lines.append("")

        # Load all step outputs
        try:
            step1_output = self.load_step_output('step1')
            step2_output = self.load_step_output('step2')
            step3_output = self.load_step_output('step3')
            step4_output = self.load_step_output('step4')
            step5_output = self.load_step_output('step5')
            step6_output = self.load_step_output('step6')
            step7_output = self.load_step_output('step7')
        except Exception as e:
            self.logger.warning(f"Could not load all step outputs: {e}")
            # Continue with whatever we can load
            step1_output = {}
            step2_output = {}
            step3_output = {}
            step4_output = {}
            step5_output = {}
            step6_output = {}
            step7_output = {}

        # Step 1: Creative Direction
        lines.append("-"*80)
        lines.append("STEP 1: CREATIVE DIRECTION")
        lines.append("-"*80)
        if step1_output:
            self._add_step1_summary(lines, step1_output.get('final_output', {}))
        lines.append("")

        # Step 2: Image Prompts
        lines.append("-"*80)
        lines.append("STEP 2: IMAGE GENERATION PROMPTS")
        lines.append("-"*80)
        if step2_output:
            self._add_step2_summary(lines, step2_output.get('final_output', {}))
        lines.append("")

        # Step 3: Video Prompts
        lines.append("-"*80)
        lines.append("STEP 3: VIDEO GENERATION PROMPTS")
        lines.append("-"*80)
        if step3_output:
            self._add_step3_summary(lines, step3_output.get('final_output', {}))
        lines.append("")

        # Step 4: Text Overlays
        lines.append("-"*80)
        lines.append("STEP 4: TEXT OVERLAY")
        lines.append("-"*80)
        if step4_output:
            self._add_step4_summary(lines, step4_output.get('final_output', {}))
        lines.append("")

        # Step 5: Title & Description
        lines.append("-"*80)
        lines.append("STEP 5: TITLE & DESCRIPTION")
        lines.append("-"*80)
        if step5_output:
            self._add_step5_summary(lines, step5_output.get('final_output', {}))
        lines.append("")

        # Step 6: Music
        lines.append("-"*80)
        lines.append("STEP 6: MUSIC GENERATION")
        lines.append("-"*80)
        if step6_output:
            self._add_step6_summary(lines, step6_output.get('final_output', {}))
        lines.append("")

        # Step 7: Text Colors
        lines.append("-"*80)
        lines.append("STEP 7: TEXT OVERLAY COLORS")
        lines.append("-"*80)
        if step7_output:
            self._add_step7_summary(lines, step7_output.get('final_output', {}))
        lines.append("")

        # Footer
        lines.append("="*80)
        lines.append("END OF WORKFLOW SUMMARY")
        lines.append("="*80)

        return '\n'.join(lines)

    def _add_step1_summary(self, lines: list, output: Dict) -> None:
        """Add Step 1 details to summary."""
        user_inputs = output.get('user_inputs', {})
        selected_idea = output.get('selected_idea', {})
        scene_summary = output.get('scene_summary', {})

        lines.append(f"Duration: {user_inputs.get('duration', 'N/A')}")
        lines.append(f"Tone: {user_inputs.get('tone_selection', 'N/A')}")
        lines.append(f"Theme: {user_inputs.get('theme_selection', 'N/A')}")
        lines.append(f"Clarifiers: {user_inputs.get('clarifiers', 'N/A')}")
        lines.append("")
        lines.append("Selected Idea:")
        lines.append(f"  Title: {selected_idea.get('idea_title', 'N/A')}")
        lines.append(f"  Description: {selected_idea.get('idea_description', 'N/A')}")
        lines.append("")
        if scene_summary:
            visual = scene_summary.get('visual_scene_plan', {})
            lines.append("Scene Summary:")
            lines.append(f"  Environment: {visual.get('environment_type', 'N/A')}")
            lines.append(f"  Camera: {visual.get('camera_framing', 'N/A')}")
            lines.append(f"  Lighting: {visual.get('light_direction', 'N/A')}")
            lines.append(f"  Color Tone: {visual.get('emotional_color_tone', 'N/A')}")

    def _add_step2_summary(self, lines: list, output: Dict) -> None:
        """Add Step 2 details to summary."""
        prompts = output.get('prompts', {})
        for model_key, prompt_text in prompts.items():
            lines.append(f"{model_key}:")
            preview = prompt_text[:300] + "..." if len(prompt_text) > 300 else prompt_text
            lines.append(f"  {preview}")
            lines.append(f"  (Length: {len(prompt_text)} characters)")
            lines.append("")

    def _add_step3_summary(self, lines: list, output: Dict) -> None:
        """Add Step 3 details to summary."""
        lines.append(f"Image Path: {output.get('image_path', 'N/A')}")
        lines.append("")

        motion = output.get('motion_2_0', {})
        if motion:
            lines.append("Motion 2.0 Prompts:")
            for key, value in motion.items():
                lines.append(f"  {key.replace('_', ' ').title()}:")
                preview = value[:200] + "..." if len(value) > 200 else value
                lines.append(f"    {preview}")
                lines.append(f"    (Length: {len(value)} characters)")
            lines.append("")

        midjourney = output.get('midjourney_animate', {})
        if midjourney:
            lines.append("Midjourney Animate Prompts:")
            for key, value in midjourney.items():
                lines.append(f"  {key.replace('_', ' ').title()}:")
                preview = value[:200] + "..." if len(value) > 200 else value
                lines.append(f"    {preview}")
                lines.append(f"    (Length: {len(value)} characters)")

    def _add_step4_summary(self, lines: list, output: Dict) -> None:
        """Add Step 4 details to summary."""
        selected_para = output.get('selected_paragraph', {})
        if selected_para:
            lines.append("Selected Paragraph:")
            lines.append(f"  Type: {selected_para.get('type', 'N/A')}")
            lines.append(f"  Text: {selected_para.get('text', 'N/A')}")

    def _add_step5_summary(self, lines: list, output: Dict) -> None:
        """Add Step 5 details to summary."""
        titles = output.get('titles', [])
        descriptions = output.get('descriptions', [])

        if titles:
            lines.append(f"Generated {len(titles)} titles:")
            for i, title in enumerate(titles[:5], 1):  # Show first 5
                lines.append(f"  {i}. {title}")
            if len(titles) > 5:
                lines.append(f"  ... and {len(titles) - 5} more")
            lines.append("")

        if descriptions:
            lines.append(f"Generated {len(descriptions)} descriptions:")
            for i, desc in enumerate(descriptions[:3], 1):  # Show first 3
                text = desc.get('text', '') if isinstance(desc, dict) else desc
                preview = text[:100] + "..." if len(text) > 100 else text
                lines.append(f"  {i}. {preview}")
            if len(descriptions) > 3:
                lines.append(f"  ... and {len(descriptions) - 3} more")

    def _add_step6_summary(self, lines: list, output: Dict) -> None:
        """Add Step 6 details to summary."""
        lines.append(f"Selected Option: {output.get('selected_option_name', 'N/A')}")
        lines.append(f"Description: {output.get('selected_option_description', 'N/A')}")
        lines.append(f"Track Title: {output.get('track_title', 'N/A')}")
        lines.append("")
        lines.append("ElevenLabs Prompts:")
        lines.append(f"  Technical: {len(output.get('elevenlabs_prompt_technical', ''))} characters")
        lines.append(f"  Theatrical: {len(output.get('elevenlabs_prompt_theatrical', ''))} characters")

    def _add_step7_summary(self, lines: list, output: Dict) -> None:
        """Add Step 7 details to summary."""
        lines.append(f"Text Placement: {output.get('placement', 'N/A')}")
        lines.append(f"Selected Combination: #{output.get('selected_combo_number', 'N/A')}")
        lines.append(f"Theme: {output.get('selected_theme_name', 'N/A')}")
        lines.append("")

        selected_option = output.get('selected_option', {})
        if selected_option:
            lines.append("Color Details:")
            lines.append(f"  Font: {selected_option.get('font_name', 'N/A')}")
            lines.append(f"  Text Color: {selected_option.get('text_color', 'N/A')}")
            lines.append(f"  Stroke Color: {selected_option.get('stroke_color', 'N/A')}")
            lines.append(f"  Shadow Color: {selected_option.get('shadow_color', 'N/A')}")
            lines.append(f"  Shadow Opacity: {selected_option.get('shadow_opacity', 'N/A')}")
            lines.append(f"  Shadow Angle: {selected_option.get('shadow_angle', 'N/A')}°")
