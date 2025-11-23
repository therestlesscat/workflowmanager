"""
Step 4 and 6 refinement

Mixin for WorkflowProcessor class.
Contains methods: _call_step6_refinement, _regenerate_step4_paragraphs
NO LOGIC CHANGES - exact copy of original code
"""

from typing import Dict, List, Optional, Any

class Step4RefinementMixin:
    """Mixin class containing step 4 and 6 refinement."""

    def _call_step6_refinement(self, current_technical: str, current_theatrical: str, current_title: str, feedback: str, refinement_history: list) -> Dict:
        """Call API to refine music prompts with history context.

        Args:
            current_technical: Current technical prompt
            current_theatrical: Current theatrical prompt
            current_title: Current track title
            feedback: User feedback
            refinement_history: Previous refinement iterations

        Returns:
            Dict with refined prompts
        """
        system_message = "You are an AI that refines music generation prompts for ElevenLabs based on user feedback. You will see the full history of changes and must generate improved prompts that incorporate the requested modifications."

        prompt = "# TASK: Refine Music Generation Prompts\n\n"

        # Include refinement history
        if refinement_history:
            prompt += "## REFINEMENT HISTORY\n"
            prompt += "Previous iterations and changes:\n\n"
            for entry in refinement_history:
                prompt += f"### Iteration {entry['iteration']} ({entry['timestamp']})\n"
                prompt += f"Feedback: {entry['feedback']}\n"
                prev = entry['previous_prompts']
                prompt += f"Previous title: {prev.get('track_title', '')}\n"
                prompt += f"Previous technical: {prev.get('elevenlabs_prompt_technical', '')[:200]}...\n"
                prompt += f"Previous theatrical: {prev.get('elevenlabs_prompt_theatrical', '')[:200]}...\n"
                refined = entry['refined_prompts']
                prompt += f"Refined title: {refined.get('track_title', '')}\n"
                prompt += f"Refined technical: {refined.get('elevenlabs_prompt_technical', '')[:200]}...\n"
                prompt += f"Refined theatrical: {refined.get('elevenlabs_prompt_theatrical', '')[:200]}...\n\n"
            prompt += "="*80 + "\n\n"

        # Current prompts
        prompt += "## CURRENT PROMPTS\n\n"
        prompt += f"**Track Title**: {current_title}\n\n"
        prompt += f"**Technical Prompt**:\n{current_technical}\n\n"
        prompt += f"**Theatrical Prompt**:\n{current_theatrical}\n\n"

        # Feedback
        prompt += "## REQUESTED CHANGES\n\n"
        prompt += f"Feedback: {feedback}\n\n"

        # Instructions
        prompt += "## INSTRUCTIONS\n\n"
        prompt += "Generate refined prompts that:\n"
        prompt += "1. Incorporate the specific feedback provided\n"
        prompt += "2. Maintain consistency with the music direction\n"
        prompt += "3. Preserve any positive aspects from current versions\n"
        prompt += "4. Take into account the full history to avoid repeating mistakes\n\n"

        prompt += "Return a JSON object:\n"
        prompt += '{\n'
        prompt += '  "track_title": "refined title",\n'
        prompt += '  "elevenlabs_prompt_technical": "refined technical prompt",\n'
        prompt += '  "elevenlabs_prompt_theatrical": "refined theatrical prompt"\n'
        prompt += '}'

        messages = [
            {"role": "system", "content": system_message},
            {"role": "user", "content": prompt}
        ]

        try:
            content_str = self.ai_provider.call_api(messages, cancel_event=None)
            response = self._parse_json_response(content_str)
            return response
        except Exception as e:
            self.logger.error(f"Error during refinement API call: {e}")
            return {}


    def _regenerate_step4_paragraphs(self, current_text_sets: list, feedback: str, refinement_history: list, step: Dict) -> Dict:
        """Regenerate all text_sets (paragraphs) with user feedback.

        Args:
            current_text_sets: Current text_sets data
            feedback: User feedback (can be empty)
            refinement_history: Previous regeneration iterations
            step: Step configuration

        Returns:
            Dict with 'text_sets' key containing new paragraphs
        """
        system_message = "You are an AI that generates narrative paragraph text overlays for lofi/anime videos based on user feedback. You will see the full history of changes and must generate improved text that incorporates the requested modifications."

        prompt = "# TASK: Regenerate Text Paragraphs\n\n"

        # Include regeneration history
        if refinement_history:
            prompt += "## REGENERATION HISTORY\n"
            prompt += "Previous iterations and changes:\n\n"
            for entry in refinement_history:
                prompt += f"### Iteration {entry['iteration']} ({entry['timestamp']})\n"
                prompt += f"Feedback: {entry.get('feedback', 'N/A')}\n"
                prompt += "Previous paragraphs: (showing first 3 examples)\n"
                prev_sets = entry.get('previous_text_sets', [])
                for set_idx, text_set in enumerate(prev_sets[:1], 1):  # Show 1 set
                    set_id = text_set.get('set_id', f'set_{set_idx}')
                    prompt += f"  {set_id.upper()}:\n"
                    for para in text_set.get('paragraphs', [])[:2]:  # Show 2 paragraphs per set
                        para_type = para.get('type', 'unknown')
                        sentences = para.get('sentences', [])
                        prompt += f"    [{para_type.upper()}]: {' '.join(sentences)}\n"
                prompt += "\n"
            prompt += "="*80 + "\n\n"

        # Current paragraphs
        prompt += "## CURRENT PARAGRAPHS\n\n"
        prompt += "Current text_sets (showing all):\n"
        for set_idx, text_set in enumerate(current_text_sets, 1):
            set_id = text_set.get('set_id', f'set_{set_idx}')
            prompt += f"  {set_id.upper()}:\n"
            for para in text_set.get('paragraphs', []):
                para_type = para.get('type', 'unknown')
                sentences = para.get('sentences', [])
                prompt += f"    [{para_type.upper()}]: {' '.join(sentences)}\n"
        prompt += "\n"

        # Feedback
        prompt += "## REQUESTED CHANGES\n\n"
        if feedback:
            prompt += f"Feedback: {feedback}\n\n"
        else:
            prompt += "No specific feedback provided. Generate new variations that:\n"
            prompt += "- Maintain the same emotional tone and distribution\n"
            prompt += "- Use different phrasing and vocabulary\n"
            prompt += "- Feel fresh but stay true to the original intent\n\n"

        # Get parameters from step config
        sentences_per_paragraph = 3  # default
        num_sets = 3  # default
        paragraphs_per_set = 6  # default

        try:
            execution = step.get('execution', [{}])[0]
            dynamic_input = execution.get('dynamic_input', {})

            # Get sentences_per_paragraph
            spp_value = dynamic_input.get('sentences_per_paragraph', '{sentences_per_paragraph}')
            if isinstance(spp_value, str):
                spp_key = spp_value.strip('{}')
                sentences_per_paragraph = self.user_inputs.get(spp_key, 3)
            else:
                sentences_per_paragraph = spp_value

            # Get num_sets and paragraphs_per_set from output_format
            output_format = execution.get('prompt_structure', {}).get('output_format', {})
            if 'text_sets' in output_format:
                text_sets_spec = output_format['text_sets']
                num_sets = text_sets_spec[0] if isinstance(text_sets_spec, list) else 3
                if isinstance(text_sets_spec, list) and len(text_sets_spec) > 0:
                    if isinstance(text_sets_spec[0], dict) and 'paragraphs' in text_sets_spec[0]:
                        para_spec = text_sets_spec[0]['paragraphs']
                        paragraphs_per_set = para_spec[0] if isinstance(para_spec, list) else 6
        except:
            pass

        # Instructions
        prompt += "## INSTRUCTIONS\n\n"
        prompt += "Generate new text_sets that:\n"
        prompt += "1. Incorporates the specific feedback (if provided)\n"
        prompt += f"2. Generates exactly {num_sets} sets (labeled set_a, set_b, set_c)\n"
        prompt += f"3. Each set has exactly {paragraphs_per_set} paragraphs (mix of ADDRESSED and NON-ADDRESSED)\n"
        prompt += f"4. Each paragraph has exactly {sentences_per_paragraph} sentences\n"
        prompt += "5. Each sentence must be 40-60 characters in length\n"
        prompt += "6. Takes into account regeneration history to avoid repeating past mistakes\n"
        prompt += "7. ADDRESSED paragraphs use 'you' / second person\n"
        prompt += "8. NON-ADDRESSED paragraphs are introspective/abstract, no 'you'\n\n"

        prompt += "Return a JSON object matching this structure:\n"
        prompt += '{\n'
        prompt += '  "text_sets": [\n'
        prompt += '    {\n'
        prompt += '      "set_id": "set_a",\n'
        prompt += '      "paragraphs": [\n'
        prompt += '        {"type": "addressed" or "non_addressed", "sentences": ["...", "...", ...]},\n'
        prompt += '        ...\n'
        prompt += '      ]\n'
        prompt += '    },\n'
        prompt += '    ...\n'
        prompt += '  ]\n'
        prompt += '}'

        messages = [
            {"role": "system", "content": system_message},
            {"role": "user", "content": prompt}
        ]

        try:
            content_str = self.ai_provider.call_api(messages, cancel_event=None)
            response = self._parse_json_response(content_str)
            return response
        except Exception as e:
            self.logger.error(f"Error during regeneration API call: {e}")
            return {}


