"""
Incomplete selection completion

Mixin for WorkflowProcessor class.
Contains methods: _complete_incomplete_selection, _display_options_table
NO LOGIC CHANGES - exact copy of original code
"""

from typing import Dict, List, Optional, Any

class SelectionProcessorMixin:
    """Mixin class containing incomplete selection completion."""

    def _complete_incomplete_selection(self, step_id: str, step: Dict, step_output: Dict, output_file: str) -> bool:
        """Complete the selection for a step that has data but no selection.

        Args:
            step_id: The step ID
            step: The step definition from workflow
            step_output: The loaded step output data
            output_file: Path to the output file

        Returns:
            True if selection was completed and saved successfully
        """
        final_output = step_output.get('final_output', {})

        self.logger.info(f"\n{'='*80}")
        self.logger.info(f"🔄 Resuming {step_id} - data exists, selection needed")
        self.logger.info(f"   File: {output_file}")
        self.logger.info(f"{'='*80}\n")

        try:
            if step_id == 'step1':
                # Display ideas and get selection
                ideas = final_output.get('ideas', [])
                self.user_inputs['ideas'] = ideas
                self.user_inputs['api_response'] = {'ideas': ideas}

                # Display and get selection
                self._display_concepts_table(ideas, 'ideas', {'ideas': ideas})
                selected_concept, selected_idea = self._get_concept_selection(ideas)

                if selected_concept is not None:
                    # Store selection
                    self.user_inputs['selected_idea'] = selected_idea

                    # Update step output and save
                    step_output['final_output']['selected_idea'] = selected_idea
                    with open(output_file, 'w', encoding='utf-8') as f:
                        json.dump(step_output, f, indent=2, ensure_ascii=False)
                    self.logger.info(f"✅ Selection saved to {output_file}\n")
                    return True

            elif step_id == 'step4':
                # Display text sets and get selection
                text_sets = final_output.get('text_sets', [])
                self.user_inputs['text_sets'] = text_sets
                self.user_inputs['api_response'] = {'text_sets': text_sets}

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
                self.logger.info("📝 GENERATED PARAGRAPHS")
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

                # Ask user to select 1 paragraph (with rerun option)
                self.logger.info(f"\n{'='*80}")
                self.logger.info("Select 1 paragraph:")
                self.logger.info(f"{'='*80}")

                # Support rerun in resume path
                refinement_history = step_output.get('refinement_history', [])
                max_reruns = 5
                rerun_count = len(refinement_history)  # Continue from where we left off

                selected_idx = None
                should_rerun = False

                while selected_idx is None and not should_rerun:
                    try:
                        selection = input(f"\nEnter paragraph number (1-{len(all_paragraphs)}) or 'r' to rerun with feedback: ").strip().lower()

                        if selection == 'r':
                            # User wants to rerun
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
                    # User chose to rerun - regenerate paragraphs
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

                    # Regenerate paragraphs
                    self.logger.info(f"\n{'='*80}")
                    self.logger.info("🔄 REGENERATING TEXT PARAGRAPHS...")
                    self.logger.info(f"{'='*80}\n")

                    new_content = self._regenerate_step4_paragraphs(
                        current_text_sets=text_sets,
                        feedback=feedback,
                        refinement_history=refinement_history,
                        step=step
                    )

                    if new_content and 'text_sets' in new_content:
                        # Store regeneration in history
                        history_entry = {
                            'iteration': rerun_count,
                            'timestamp': datetime.now().isoformat(),
                            'feedback': feedback if feedback else "(no specific feedback - regeneration requested)",
                            'previous_text_sets': text_sets,
                            'regenerated_text_sets': new_content['text_sets']
                        }
                        refinement_history.append(history_entry)

                        # Update step output with new text_sets
                        step_output['final_output']['text_sets'] = new_content['text_sets']
                        step_output['refinement_history'] = refinement_history

                        # Save updated output (without selected_paragraph since we're regenerating)
                        if 'selected_paragraph' in step_output['final_output']:
                            del step_output['final_output']['selected_paragraph']

                        with open(output_file, 'w', encoding='utf-8') as f:
                            json.dump(step_output, f, indent=2, ensure_ascii=False)

                        # Clear cache
                        if 'step4' in self.step_outputs_cache:
                            del self.step_outputs_cache['step4']

                        # Recursively call this function again to display new paragraphs and get selection
                        return self._complete_incomplete_selection(step_id, step, step_output, output_file)
                    else:
                        self.logger.error("Failed to regenerate paragraphs")
                        return False

                # Get the selected paragraph
                selected_para = all_paragraphs[selected_idx - 1].copy()
                selected_para['paragraph_id'] = 1  # Renumber as 1
                del selected_para['source_set_id']  # Remove tracking field

                # Store selection
                self.user_inputs['selected_paragraph'] = selected_para

                # Update step output and save
                step_output['final_output']['selected_paragraph'] = selected_para
                with open(output_file, 'w', encoding='utf-8') as f:
                    json.dump(step_output, f, indent=2, ensure_ascii=False)
                self.logger.info(f"\n✅ Selection saved to {output_file}\n")
                return True

            elif step_id == 'step6':
                # Display music options and get selection
                dynamic_options = final_output.get('dynamic_options', [])

                # Load duration from step1 if not already in user_inputs
                if 'duration' not in self.user_inputs:
                    try:
                        step1_output = self._load_step_output('step1')
                        duration = step1_output.get('final_output', {}).get('user_inputs', {}).get('duration', 30)
                        self.user_inputs['duration'] = duration
                    except:
                        self.user_inputs['duration'] = 30  # Default

                # Base music options (hardcoded 1-5)
                base_options = [
                    {"name": "Lo-Fi Warm Horizon", "description": "Soft vinyl hum, slow swing rhythm, cozy nostalgia."},
                    {"name": "Soft Piano Glow", "description": "Felt piano resonance with slow decay and warm emotional clarity."},
                    {"name": "Acoustic Gentle Brightness", "description": "Finger-picked guitar, open-air mix, hopeful calm."},
                    {"name": "Ambient Reflection", "description": "Airy pads, slow harmonic movement, delicate chimes."},
                    {"name": "Minimal Strings of Hope", "description": "Light cello and violin blend, gradual emotional rise."}
                ]

                # Display all options
                self.logger.info(f"\n{'='*80}")
                self.logger.info("🎵 MUSIC DIRECTION OPTIONS")
                self.logger.info(f"{'='*80}\n")

                self.logger.info("BASE OPTIONS (1-5):\n")
                for idx, option in enumerate(base_options, 1):
                    self.logger.info(f"{idx}. {option['name']}")
                    self.logger.info(f"   {option['description']}\n")

                self.logger.info(f"{'─'*80}\n")
                self.logger.info("DYNAMIC PROJECT OPTIONS (6-10):\n")
                for idx, option in enumerate(dynamic_options, 6):
                    self.logger.info(f"{idx}. {option['name']}")
                    self.logger.info(f"   {option['description']}\n")

                # Ask user to select
                self.logger.info(f"{'='*80}")
                selected_idx = None
                while selected_idx is None:
                    try:
                        selection = input("\nPlease select a music direction (1-10): ").strip()
                        idx = int(selection)
                        if 1 <= idx <= 10:
                            selected_idx = idx
                            # Get selected option details
                            if idx <= 5:
                                selected_option = base_options[idx - 1]
                            else:
                                selected_option = dynamic_options[idx - 6]

                            self.logger.info(f"\n✓ Selected: {idx}. {selected_option['name']}")

                            # Calculate audio duration based on video duration
                            video_duration = self.user_inputs.get('duration', 30)
                            duration_map = {15: 20, 30: 40, 60: 60}
                            audio_duration = duration_map.get(video_duration, 40)

                            # Store selection in user_inputs
                            self.user_inputs['selected_option_number'] = idx
                            self.user_inputs['selected_option_name'] = selected_option['name']
                            self.user_inputs['selected_option_description'] = selected_option['description']
                            self.user_inputs['audio_duration'] = audio_duration

                            # Update step output and save
                            step_output['final_output']['selected_option_number'] = idx
                            step_output['final_output']['selected_option_name'] = selected_option['name']
                            step_output['final_output']['selected_option_description'] = selected_option['description']
                            with open(output_file, 'w', encoding='utf-8') as f:
                                json.dump(step_output, f, indent=2, ensure_ascii=False)
                            self.logger.info(f"✅ Selection saved to {output_file}\n")
                            return True
                        else:
                            self.logger.warning("Please enter a number between 1 and 10")
                    except ValueError:
                        self.logger.warning("Please enter a valid number")

            elif step_id == 'step7':
                # Display color themes and get selection
                themes = final_output.get('themes', [])
                placement = final_output.get('placement', 'unknown')
                self.user_inputs['placement'] = placement

                self._display_and_select_color_themes({'themes': themes})

                # Selection is stored in user_inputs by the display method
                if 'selected_combo_number' in self.user_inputs:
                    # Update step output and save
                    step_output['final_output']['selected_combo_number'] = self.user_inputs['selected_combo_number']
                    step_output['final_output']['selected_theme_name'] = self.user_inputs['selected_theme_name']
                    step_output['final_output']['selected_option'] = self.user_inputs['selected_option']
                    with open(output_file, 'w', encoding='utf-8') as f:
                        json.dump(step_output, f, indent=2, ensure_ascii=False)
                    self.logger.info(f"✅ Selection saved to {output_file}\n")
                    return True

        except Exception as e:
            self.logger.error(f"Error completing selection for {step_id}: {e}")
            import traceback
            traceback.print_exc()

        return False


    def _display_options_table(self, options: List[Dict], is_multiple: bool = False) -> None:
        """Display options in a formatted table."""
        table_data = [[i+1, opt['label'], opt.get('description', '')]
                     for i, opt in enumerate(options)]
        headers = ['#', 'Option', 'Description']
        self.logger.info(f"\n{tabulate(table_data, headers=headers, tablefmt='grid')}")
        if is_multiple:
            self.logger.info("You can select multiple options by entering numbers separated by commas or spaces (e.g., 1,3,5 or 1 3 5)")


