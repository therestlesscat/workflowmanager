"""
Prompt execution - Part 2

Mixin for WorkflowProcessor class.
Contains methods: _process_prompt_execution_step (continued), _parse_json_response
NO LOGIC CHANGES - exact copy of original code
"""

from typing import Dict, List, Optional, Any

class PromptExecutionMixinPart2:
    """Mixin class containing prompt execution (part 2)."""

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
                            new_content = self._regenerate_step4_paragraphs(
                                current_text_sets=text_sets,
                                feedback=feedback,
                                refinement_history=refinement_history,
                                step=step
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
                    # Save output immediately after selection (include refinement history)
                    if step and output_file:
                        try:
                            step_output = self._construct_step_output(step)
                            # Include refinement history if any
                            if refinement_history:
                                step_output['refinement_history'] = refinement_history
                            with open(output_file, 'w', encoding='utf-8') as f:
                                json.dump(step_output, f, indent=2, ensure_ascii=False)
                            self.logger.info(f"\n✅ Step output saved to {output_file}")
                            # Clear cache so next load gets fresh data
                            if 'step4' in self.step_outputs_cache:
                                del self.step_outputs_cache['step4']
                        except Exception as e:
                            self.logger.error(f"Error saving step output: {str(e)}")
                            raise
                # Special handling for captions (step 5) - display titles and descriptions
                elif 'titles' in content and 'descriptions' in content:
                    titles = content.get('titles', [])
                    descriptions = content.get('descriptions', [])
                    # Display in formatted code block style
                    self.logger.info(f"\n{'='*80}")
                    self.logger.info("📝 GENERATED CAPTIONS")
                    self.logger.info(f"{'='*80}\n")
                    # Display titles
                    self.logger.info("### Titles (40–60 characters)\n")
                    for idx, title in enumerate(titles, 1):
                        char_count = len(title)
                        self.logger.info(f"{idx}) {title} ({char_count} chars)")
                    # Display descriptions
                    self.logger.info(f"\n### Descriptions (240–300 characters)\n")
                    for idx, desc in enumerate(descriptions, 1):
                        text = desc.get('text', '')
                        emojis = desc.get('emojis', '')
                        full_text = f"{text}{emojis}"
                        char_count = len(full_text)
                        self.logger.info(f"{idx}) {full_text} ({char_count} chars)")
                        self.logger.info("")
                    # Save output immediately after display
                    if step and output_file:
                        try:
                            step_output = self._construct_step_output(step)
                            with open(output_file, 'w', encoding='utf-8') as f:
                                json.dump(step_output, f, indent=2, ensure_ascii=False)
                            self.logger.info(f"✅ Step output saved to {output_file}\n")
                        except Exception as e:
                            self.logger.error(f"Error saving step output: {str(e)}")
                            raise
                # Special handling for step7 color themes - display and select
                elif 'themes' in content and isinstance(content.get('themes'), list):
                    self._display_and_select_color_themes(content)
                # Special handling for step6 dynamic music options - display and select
                elif 'dynamic_options' in content:
                    dynamic_options = content.get('dynamic_options', [])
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
                                # Store selection in user_inputs for execution[1]
                                self.user_inputs['selected_option_number'] = idx
                                self.user_inputs['selected_option_name'] = selected_option['name']
                                self.user_inputs['selected_option_description'] = selected_option['description']
                                self.user_inputs['audio_duration'] = audio_duration
                            else:
                                self.logger.warning("Please enter a number between 1 and 10")
                        except ValueError:
                            self.logger.warning("Please enter a valid number")
                # Special handling for step6 ElevenLabs prompts (both technical and theatrical)
                elif 'track_title' in content and 'elevenlabs_prompt_technical' in content and 'elevenlabs_prompt_theatrical' in content:
                    track_title = content.get('track_title', '')
                    elevenlabs_prompt_technical = content.get('elevenlabs_prompt_technical', '')
                    elevenlabs_prompt_theatrical = content.get('elevenlabs_prompt_theatrical', '')
                    # Display technical prompt
                    self.logger.info(f"\n{'='*80}")
                    self.logger.info("🎵 ELEVENLABS MUSIC PROMPT (TECHNICAL)")
                    self.logger.info(f"{'='*80}\n")
                    self.logger.info(f"**ElevenLabs Prompt — \"{track_title}\"**\n")
                    self.logger.info("```text")
                    self.logger.info(elevenlabs_prompt_technical)
                    self.logger.info("```\n")
                    # Display theatrical prompt
                    self.logger.info(f"{'='*80}")
                    self.logger.info("🎵 ELEVENLABS MUSIC PROMPT (THEATRICAL/CINEMATIC)")
                    self.logger.info(f"{'='*80}\n")
                    self.logger.info("```text")
                    self.logger.info(elevenlabs_prompt_theatrical)
                    self.logger.info("```\n")
                    # Save output immediately after display
                    if step and output_file:
                        try:
                            step_output = self._construct_step_output(step)
                            with open(output_file, 'w', encoding='utf-8') as f:
                                json.dump(step_output, f, indent=2, ensure_ascii=False)
                            self.logger.info(f"✅ Step output saved to {output_file}\n")
                            # Clear cache so next load gets fresh data from file
                            if 'step6' in self.step_outputs_cache:
                                del self.step_outputs_cache['step6']
                        except Exception as e:
                            self.logger.error(f"Error saving step output: {str(e)}")
                            raise
                    # Always offer refinement options after generating music prompts
                    while True:
                        method = self._refine_step6_method(step_output, step)
                        if method == 'reselect':
                            # Re-select music option and regenerate
                            reselect_result = self._reselect_step6_music(step_output, step)
                            if reselect_result:
                                # Reload and display new prompts
                                step_output = self._load_step_output('step6')
                                track_title = step_output.get('final_output', {}).get('track_title', '')
                                elevenlabs_prompt_technical = step_output.get('final_output', {}).get('elevenlabs_prompt_technical', '')
                                elevenlabs_prompt_theatrical = step_output.get('final_output', {}).get('elevenlabs_prompt_theatrical', '')
                                self.logger.info(f"\n{'='*80}")
                                self.logger.info("🎵 NEW MUSIC PROMPTS")
                                self.logger.info(f"{'='*80}\n")
                                self.logger.info(f"Track Title: {track_title}\n")
                                self.logger.info("Technical Prompt:")
                                self.logger.info(elevenlabs_prompt_technical)
                                self.logger.info("\nTheatrical Prompt:")
                                self.logger.info(elevenlabs_prompt_theatrical)
                                # Loop back to ask what to do next
                        elif method == 'refine':
                            # Refine with feedback
                            refine_result = self._refine_step6_prompts(step_output)
                            if refine_result:
                                # Reload and display refined prompts
                                self.logger.info("\n✓ Music prompts updated successfully!")
                                step_output = self._load_step_output('step6')
                                track_title = step_output.get('final_output', {}).get('track_title', '')
                                elevenlabs_prompt_technical = step_output.get('final_output', {}).get('elevenlabs_prompt_technical', '')
                                elevenlabs_prompt_theatrical = step_output.get('final_output', {}).get('elevenlabs_prompt_theatrical', '')
                                self.logger.info(f"\n{'='*80}")
                                self.logger.info("🎵 REFINED MUSIC PROMPTS")
                                self.logger.info(f"{'='*80}\n")
                                self.logger.info(f"Track Title: {track_title}\n")
                                self.logger.info("Technical Prompt:")
                                self.logger.info(elevenlabs_prompt_technical)
                                self.logger.info("\nTheatrical Prompt:")
                                self.logger.info(elevenlabs_prompt_theatrical)
                                # Loop back to ask what to do next
                        else:
                            # User chose to continue
                            break
                else:
                    # For other responses, show JSON
                    self.logger.info("\nGenerated Response:")
                    self.logger.info(json.dumps(content, indent=2))
                # If no selection needed, just store the response and return
                if not needs_selection:
                    # Handle scene summary response (execution 3)
                    if 'scene_summary' in content:
                        self.user_inputs['scene_summary'] = content['scene_summary']
                        self.logger.debug("Stored scene summary in user inputs")
                    return
                # Selection IS required - find and display concepts
                self.logger.info("Processing concepts for user selection...")
                # Find the array field in output format (this will be our concepts)
                concept_field = None
                output_format = None
                if 'prompt_structure' in execution and 'output_format' in execution['prompt_structure']:
                    output_format = execution['prompt_structure']['output_format']
                    for field, spec in output_format.items():
                        if isinstance(spec, list) or (isinstance(spec, dict) and spec.get('type') == 'array'):
                            concept_field = field
                            self.logger.debug(f"Found concept field: {concept_field}")
                            break
                if not concept_field:
                    self.logger.error("No array field found in output_format. Cannot display concepts.")
                    return
                if concept_field not in content:
                    self.logger.error(f"Response missing expected field: {concept_field}")
                    return
                # Get concepts from response
                concepts = content[concept_field]
                if not concepts or not isinstance(concepts, list):
                    self.logger.error(f"Invalid or empty concepts in field: {concept_field}")
                    return
                # Store concepts for later use
                self.user_inputs[concept_field] = concepts
                self.logger.debug(f"Stored {len(concepts)} concepts")
                # Display concepts
                self._display_concepts_table(concepts, concept_field, output_format)
                # Get user selection (may return None for rerun request)
                selected_concept, selected_idea = self._get_concept_selection(concepts)
                # Check if user wants to rerun
                if selected_concept is None:
                    self.logger.info("\n🔄 Regenerating with fresh results...")
                    rerun_count += 1
                    # Store full aesthetic objects to avoid duplicates and for future fallback
                    new_aesthetics = []
                    for concept in concepts:
                        if concept.get('aesthetic_title') or concept.get('title'):
                            # Store the full concept object with all its data
                            new_aesthetics.append(concept)
                    previous_results.extend(new_aesthetics)
                    # Check if execution supports feedback for reruns
                    if execution.get('rerun_feedback_prompt'):
                        feedback = input(f"\n{execution['rerun_feedback_prompt']}\n(Press Enter to skip): ").strip()
                        if feedback:
                            rerun_feedback = feedback
                            self.logger.info(f"Feedback recorded: {feedback}")
                    continue  # Loop back to regenerate
                # User made a selection - store and exit loop
                self.user_inputs['selected_idea'] = selected_idea
                self.user_inputs['selected_concept'] = selected_concept
                # Create display string
                main_title = selected_concept.get('aesthetic_title', selected_concept.get('title', ''))
                sub_title = selected_idea.get('title', '')
                self.user_inputs['selected_item_display'] = f"{main_title}: {sub_title}"
                self.logger.info("\n=== Selected Context ===")
                self._log_nested_dict(selected_concept)
                self.logger.debug("Selection stored successfully")
                break  # Exit loop after successful selection
            except (json.JSONDecodeError, KeyError, ValueError) as e:
                self.logger.error(f"Error processing API response: {str(e)}")
                raise
    def _parse_json_response(self, content_str: str) -> dict:
        """Parse JSON from API response, handling various formats."""
        try:
            return json.loads(content_str)
        except json.JSONDecodeError as e:
            self.logger.debug(f"Direct JSON parsing failed: {e}")
            self.logger.debug("Trying to extract JSON content from response")
            # Look for content between the outermost { and }
            json_start = content_str.find('{')
            if json_start >= 0:
                brace_count = 0
                json_end = -1
                for i in range(json_start, len(content_str)):
                    if content_str[i] == '{':
                        brace_count += 1
                    elif content_str[i] == '}':
                        brace_count -= 1
                        if brace_count == 0:
                            json_end = i + 1
                            break
                if json_end > json_start:
                    json_str = content_str[json_start:json_end]
                    try:
                        return json.loads(json_str)
                    except json.JSONDecodeError as parse_error:
                        self.logger.error(f"Found JSON content but it's malformed: {parse_error}")
                        # Show a preview of the malformed JSON
                        preview_length = min(500, len(json_str))
                        self.logger.error(f"Malformed JSON preview (first {preview_length} chars):")
                        self.logger.error(json_str[:preview_length])
                        if len(json_str) > preview_length:
                            self.logger.error(f"... ({len(json_str) - preview_length} more characters)")
                        raise ValueError(f"Malformed JSON in response: {parse_error}")
            self.logger.error("No JSON content found in response")
            self.logger.error(f"Response content (first 500 chars):")
            self.logger.error(content_str[:500])
            raise ValueError("No JSON content found in response")
