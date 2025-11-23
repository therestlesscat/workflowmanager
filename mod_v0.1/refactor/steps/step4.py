"""
Step 4: Text Generation (REFACTORED)

Generates text sets with addressed/non-addressed paragraphs and handles paragraph selection.
Supports rerunning with feedback to regenerate paragraphs.

REFACTORED to use core modules:
- PromptEngine for prompt construction
- APIExecutor for API calls and schema building
- DisplayFormatter for output formatting

Original: workflow_processor.py:2957-3189 (with rerun feature)
"""

from typing import Dict, List, Optional
from datetime import datetime
from .base_step import BaseStep
from core.prompt_engine import PromptEngine
from core.api_executor import APIExecutor
from core.display_formatter import DisplayFormatter


class Step4(BaseStep):
    """Step 4: Text Generation with paragraph selection and rerun support."""

    def __init__(self, *args, **kwargs):
        """Initialize Step4."""
        super().__init__(*args, **kwargs)

        # Initialize core modules
        self.prompt_engine = PromptEngine(
            resolve_reference_fn=self.resolve_reference,
            user_inputs=self.user_inputs
        )
        self.api_executor = APIExecutor(
            ai_provider=self.ai_provider,
            cancel_event=getattr(self, 'cancel_event', None)
        )
        self.display = DisplayFormatter(logger=self.logger)

    def execute(self) -> bool:
        """
        Execute Step 4: Generate and select text paragraphs with rerun support.

        Returns:
            bool: True if step completed successfully
        """
        self.display.print_header("STEP 4: TEXT GENERATION")

        # Execute the text generation
        execution = self.step_config['execution'][0]
        goal = execution.get('goal', '')
        self.logger.info(f"\n{goal}")

        # Build prompt using PromptEngine
        prompt = self.prompt_engine.build_prompt(execution, current_step_id=self.step_id)

        # Build response format using APIExecutor
        response_format = self._get_response_format_schema()

        # Execute API call
        system_message = "You are an AI that helps generate creative content based on user selections. Always respond with valid JSON format."

        content = self.api_executor.execute(
            prompt=prompt,
            system_message=system_message,
            response_format=response_format
        )

        # Store
        self.user_inputs['api_response'] = content
        self.user_inputs['execution'] = [content]

        # Handle text selection with rerun support
        if 'text_sets' in content:
            self._handle_text_selection_with_rerun(content)

        # Save output (with refinement history if any)
        step_output = self.construct_step_output()
        self.save_step_output(step_output, clear_cache=True)

        return True

    def _get_response_format_schema(self) -> Dict:
        """Get response format schema for text sets."""
        return self.api_executor.build_nested_schema(
            schema_name="text_sets_response",
            root_properties={
                "text_sets": {
                    "type": "array",
                    "items": {
                        "type": "object",
                        "properties": {
                            "set_id": {"type": "string"},
                            "paragraphs": {
                                "type": "array",
                                "items": {
                                    "type": "object",
                                    "properties": {
                                        "type": {"type": "string"},
                                        "sentences": {
                                            "type": "array",
                                            "items": {"type": "string"}
                                        }
                                    },
                                    "required": ["type", "sentences"],
                                    "additionalProperties": False
                                }
                            }
                        },
                        "required": ["set_id", "paragraphs"],
                        "additionalProperties": False
                    }
                }
            },
            root_required=["text_sets"]
        )

    def _handle_text_selection_with_rerun(self, content: Dict) -> None:
        """Handle paragraph selection with rerun support."""
        refinement_history = []
        max_reruns = 5
        rerun_count = 0

        # Loop to allow rerunning with feedback
        while rerun_count <= max_reruns:
            text_sets = content['text_sets']

            # Collect all paragraphs from all sets
            all_addressed = []
            all_non_addressed = []

            for text_set in text_sets:
                set_id = text_set.get('set_id', 'unknown')
                paragraphs = text_set.get('paragraphs', [])

                for para in paragraphs:
                    # Add set_id to paragraph for tracking
                    para_with_set = para.copy()
                    para_with_set['source_set_id'] = set_id

                    if para.get('type') == 'addressed':
                        all_addressed.append(para_with_set)
                    else:
                        all_non_addressed.append(para_with_set)

            # Combine all paragraphs for display
            all_paragraphs = all_addressed + all_non_addressed

            # Display all paragraphs
            self.logger.info(f"\n{'='*80}")
            if rerun_count == 0:
                self.logger.info("📝 GENERATED PARAGRAPHS")
            else:
                self.logger.info(f"📝 REGENERATED PARAGRAPHS (Iteration {rerun_count})")
            self.logger.info(f"{'='*80}\n")

            for idx, para in enumerate(all_paragraphs, 1):
                set_id = para.get('source_set_id', 'unknown')
                para_type = para.get('type', 'unknown')
                type_label = "ADDRESSED" if para_type == 'addressed' else "NON-ADDRESSED"
                sentences = para.get('sentences', [])

                self.logger.info(f"{'─'*80}")
                self.logger.info(f"  [{idx}] {type_label} - From {set_id.upper()}")
                self.logger.info(f"{'─'*80}")
                for sentence in sentences:
                    self.logger.info(f"    {sentence}")
                self.logger.info("")

            # Ask user to select 1 paragraph or rerun
            self.logger.info(f"\n{'='*80}")
            self.logger.info("Select 1 paragraph:")
            self.logger.info(f"{'='*80}")

            selected_idx = None
            should_rerun = False

            while selected_idx is None and not should_rerun:
                try:
                    selection = input(f"\nEnter paragraph number (1-{len(all_paragraphs)}) or 'r' to rerun with feedback: ").strip().lower()

                    if selection == 'r':
                        # User wants to rerun with feedback
                        if rerun_count >= max_reruns:
                            self.logger.warning(f"Maximum reruns ({max_reruns}) reached. Please select a paragraph.")
                            continue

                        should_rerun = True
                    else:
                        # Try to parse as number
                        idx = int(selection)
                        if 1 <= idx <= len(all_paragraphs):
                            selected_idx = idx
                            self.logger.info(f"✓ Selected paragraph {idx}")
                        else:
                            self.logger.warning(f"Please enter a number between 1 and {len(all_paragraphs)}")
                except ValueError:
                    self.logger.warning("Please enter a valid number or 'r' to rerun")

            if should_rerun:
                # Get feedback and regenerate
                rerun_count += 1

                self.logger.info(f"\n{'─'*80}")
                self.logger.info("Provide feedback for regeneration (or press Enter immediately to regenerate without specific feedback):")
                self.logger.info("Press Enter on empty line when done")
                self.logger.info("─"*80)

                feedback_lines = []
                while True:
                    line = input()
                    if line.strip() == '':
                        # Empty line - either no feedback or done collecting
                        break
                    else:
                        feedback_lines.append(line)

                feedback = '\n'.join(feedback_lines).strip()

                # Regenerate paragraphs with feedback
                self.logger.info(f"\n{'='*80}")
                self.logger.info("🔄 REGENERATING TEXT PARAGRAPHS...")
                self.logger.info(f"{'='*80}\n")

                # Call API to regenerate
                new_content = self._regenerate_paragraphs(
                    current_text_sets=text_sets,
                    feedback=feedback,
                    refinement_history=refinement_history
                )

                if new_content and 'text_sets' in new_content:
                    # Store this regeneration in history
                    history_entry = {
                        'iteration': rerun_count,
                        'timestamp': datetime.now().isoformat(),
                        'feedback': feedback if feedback else "(no specific feedback - regeneration requested)",
                        'previous_text_sets': text_sets,
                        'regenerated_text_sets': new_content['text_sets']
                    }
                    refinement_history.append(history_entry)

                    # Update content for next iteration
                    content = new_content
                    self.user_inputs['api_response'] = content
                    # Loop back to display new paragraphs
                else:
                    self.logger.error("Failed to regenerate paragraphs")
                    # Continue with current paragraphs
            else:
                # User selected a paragraph - break the loop
                break

        # Get the selected paragraph
        selected_para = all_paragraphs[selected_idx - 1].copy()
        selected_para['paragraph_id'] = 1  # Renumber as 1
        del selected_para['source_set_id']  # Remove tracking field

        # Store in expected format
        self.user_inputs['selected_paragraph'] = selected_para

        self.logger.info(f"\n✓ Selected 1 paragraph")

        # Store refinement history if any
        if refinement_history:
            self.user_inputs['refinement_history'] = refinement_history

    def _regenerate_paragraphs(self, current_text_sets: list, feedback: str, refinement_history: list) -> Optional[Dict]:
        """Regenerate all text_sets with user feedback.

        Args:
            current_text_sets: Current text_sets data
            feedback: User feedback (can be empty)
            refinement_history: Previous regeneration iterations

        Returns:
            Dict with 'text_sets' key containing new paragraphs, or None on error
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
            execution = self.step_config.get('execution', [{}])[0]
            dynamic_input = execution.get('dynamic_input', {})

            # Get sentences_per_paragraph
            spp_value = dynamic_input.get('sentences_per_paragraph', '{sentences_per_paragraph}')
            if isinstance(spp_value, str):
                spp_key = spp_value.strip('{}')
                sentences_per_paragraph = self.user_inputs.get(spp_key, 3)
            else:
                sentences_per_paragraph = spp_value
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

        try:
            response_format = self._get_response_format_schema()
            content = self.api_executor.execute(
                prompt=prompt,
                system_message=system_message,
                response_format=response_format
            )
            return content
        except Exception as e:
            self.logger.error(f"Error during regeneration API call: {e}")
            return None
