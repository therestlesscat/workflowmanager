"""
Main workflow execution - Part 3

Mixin for WorkflowProcessor class.
Contains methods: process_workflow (continued)
NO LOGIC CHANGES - exact copy of original code
"""

from typing import Dict, List, Optional, Any

class WorkflowExecutorPart3:
    """Mixin class containing main workflow execution (part 3)."""

                # Rebuild previous aesthetics and rejected ideas instruction (fresh start, no exclusions)
                exclusion_parts = []
                # Add previous aesthetics (with title + description)
                if 'previous_aesthetics' in workflow_state and workflow_state['previous_aesthetics']:
                    aesthetic_exclusions = []
                    for aesthetic in workflow_state['previous_aesthetics']:
                        if isinstance(aesthetic, dict):
                            title = aesthetic.get('aesthetic_title', '')
                            description = aesthetic.get('aesthetic_description', '')
                            if description:
                                aesthetic_exclusions.append(f'"{title}": {description}')
                            else:
                                aesthetic_exclusions.append(f'"{title}"')
                        else:
                            # Legacy string format
                            aesthetic_exclusions.append(f'"{aesthetic}"')
                    if aesthetic_exclusions:
                        excluded_aesthetics = ', '.join(aesthetic_exclusions)
                        exclusion_parts.append(f"DO NOT generate these aesthetics (used in previous attempts): {excluded_aesthetics}")
                # Add previous rejected ideas
                if 'previous_rejected_ideas' in workflow_state and workflow_state['previous_rejected_ideas']:
                    rejected_summaries = []
                    for idea in workflow_state['previous_rejected_ideas']:
                        label = idea.get('label', '')
                        desc = idea.get('description', '')
                        if label:
                            rejected_summaries.append(f'"{label}" ({desc})')
                    if rejected_summaries:
                        excluded_ideas = '\n- '.join(rejected_summaries)
                        exclusion_parts.append(f"DO NOT generate ideas similar to these previously rejected concepts:\n- {excluded_ideas}")
                # Combine all exclusions or use default message
                if exclusion_parts:
                    self.user_inputs['previous_aesthetics_instruction'] = '\n\n'.join(exclusion_parts) + '\n\nGenerate completely different and fresh concepts that are distinct from all of the above.'
                else:
                    self.user_inputs['previous_aesthetics_instruction'] = "This is the first generation - no aesthetics or ideas to exclude."
            elif mode == 2:
                # Keep settings - extract user selections and add previous aesthetics and rejected ideas to exclusion list
                self.logger.info("\n📝 Extracting current aesthetics, rejected ideas, and user selections...")
                current_aesthetics = self._get_current_aesthetics()
                rejected_ideas = self._get_rejected_ideas()
                if current_aesthetics:
                    # Initialize previous_aesthetics if it doesn't exist
                    if 'previous_aesthetics' not in workflow_state:
                        workflow_state['previous_aesthetics'] = []
                    # Convert string titles to objects if needed (for backward compatibility)
                    aesthetics_to_add = []
                    for aesthetic in current_aesthetics:
                        if isinstance(aesthetic, str):
                            # Legacy format - convert to object
                            aesthetics_to_add.append({'aesthetic_title': aesthetic})
                        else:
                            aesthetics_to_add.append(aesthetic)
                    workflow_state['previous_aesthetics'].extend(aesthetics_to_add)
                    # Remove duplicates based on aesthetic_title
                    seen_titles = set()
                    unique_aesthetics = []
                    for aesthetic in workflow_state['previous_aesthetics']:
                        if isinstance(aesthetic, dict):
                            title = aesthetic.get('aesthetic_title', '')
                            if title and title not in seen_titles:
                                seen_titles.add(title)
                                unique_aesthetics.append(aesthetic)
                        elif isinstance(aesthetic, str):
                            # Legacy string format
                            if aesthetic and aesthetic not in seen_titles:
                                seen_titles.add(aesthetic)
                                unique_aesthetics.append({'aesthetic_title': aesthetic})
                    workflow_state['previous_aesthetics'] = unique_aesthetics
                    # Log titles for display
                    titles = [a.get('aesthetic_title', str(a)) if isinstance(a, dict) else str(a) for a in current_aesthetics]
                    self.logger.info(f"   Excluded aesthetics: {', '.join(titles)}")
                else:
                    self.logger.warning("   Could not extract aesthetics from step1")
                if rejected_ideas:
                    # Initialize previous_rejected_ideas if it doesn't exist
                    if 'previous_rejected_ideas' not in workflow_state:
                        workflow_state['previous_rejected_ideas'] = []
                    workflow_state['previous_rejected_ideas'].extend(rejected_ideas)
                    # Remove duplicates based on label
                    seen_labels = set()
                    unique_rejected = []
                    for idea in workflow_state['previous_rejected_ideas']:
                        label = idea.get('label', '')
                        if label and label not in seen_labels:
                            seen_labels.add(label)
                            unique_rejected.append(idea)
                    workflow_state['previous_rejected_ideas'] = unique_rejected
                    self.logger.info(f"   Excluded rejected ideas: {len(rejected_ideas)} ideas added to exclusion list")
                else:
                    self.logger.info("   No rejected ideas to exclude")
                # Extract and save user selections (tone, theme, clarifiers) from step1
                try:
                    step1_output = self._load_step_output('step1')
                    user_inputs_from_step1 = step1_output.get('final_output', {}).get('user_inputs', {})
                    if user_inputs_from_step1:
                        workflow_state['saved_user_selections'] = {
                            'tone_selection': user_inputs_from_step1.get('tone_selection'),
                            'theme_selection': user_inputs_from_step1.get('theme_selection'),
                            'clarifiers': user_inputs_from_step1.get('clarifiers')
                        }
                        self.logger.info(f"   Saved user selections: tone={len(user_inputs_from_step1.get('tone_selection', []))}, theme={user_inputs_from_step1.get('theme_selection')}, clarifiers={len(user_inputs_from_step1.get('clarifiers', []))}")
                except Exception as e:
                    self.logger.warning(f"Could not extract user selections from step1: {e}")
                self._save_workflow_state(workflow_state)
                # Delete ALL step output files (will regenerate concepts with saved selections)
                self.logger.info("\n🗑️  Deleting all step output files (keeping settings)...")
                self._delete_workflow_files(keep_state=True, keep_step1=False)
                # Reload essential values from state (since user_inputs was cleared)
                duration = workflow_state['duration']
                if isinstance(duration, dict):
                    self.user_inputs['duration'] = duration['value']
                    self.user_inputs['_duration_object'] = duration
                else:
                    self.user_inputs['duration'] = duration
                # Rebuild previous aesthetics and rejected ideas instruction
                exclusion_parts = []
                # Add previous aesthetics (with title + description)
                if 'previous_aesthetics' in workflow_state and workflow_state['previous_aesthetics']:
                    aesthetic_exclusions = []
                    for aesthetic in workflow_state['previous_aesthetics']:
                        if isinstance(aesthetic, dict):
                            title = aesthetic.get('aesthetic_title', '')
                            description = aesthetic.get('aesthetic_description', '')
                            if description:
                                aesthetic_exclusions.append(f'"{title}": {description}')
                            else:
                                aesthetic_exclusions.append(f'"{title}"')
                        else:
                            # Legacy string format
                            aesthetic_exclusions.append(f'"{aesthetic}"')
                    if aesthetic_exclusions:
                        excluded_aesthetics = ', '.join(aesthetic_exclusions)
                        exclusion_parts.append(f"DO NOT generate these aesthetics (used in previous attempts): {excluded_aesthetics}")
                # Add previous rejected ideas
                if 'previous_rejected_ideas' in workflow_state and workflow_state['previous_rejected_ideas']:
                    rejected_summaries = []
                    for idea in workflow_state['previous_rejected_ideas']:
                        label = idea.get('label', '')
                        desc = idea.get('description', '')
                        if label:
                            rejected_summaries.append(f'"{label}" ({desc})')
                    if rejected_summaries:
                        excluded_ideas = '\n- '.join(rejected_summaries)
                        exclusion_parts.append(f"DO NOT generate ideas similar to these previously rejected concepts:\n- {excluded_ideas}")
                # Combine all exclusions or use default message
                if exclusion_parts:
                    self.user_inputs['previous_aesthetics_instruction'] = '\n\n'.join(exclusion_parts) + '\n\nGenerate completely different and fresh concepts that are distinct from all of the above.'
                else:
                    self.user_inputs['previous_aesthetics_instruction'] = "This is the first generation - no aesthetics or ideas to exclude."
            elif mode == 3:
                # Option 3: Load LAST batch of aesthetics and let user pick
                self.logger.info("\n📋 Option 3: Loading last aesthetic batch...")
                # Load last aesthetics from workflow_state.json
                if 'previous_aesthetics' not in workflow_state or not workflow_state['previous_aesthetics']:
                    self.logger.error("❌ No previous aesthetics found in workflow state!")
                    self.logger.info("   Please use Option 2 to generate new aesthetics.")
                    self.logger.info("   Continuing with current workflow...")
                    continue  # Skip restart, continue satisfaction loop
                previous_aesthetics = workflow_state['previous_aesthetics']
                # Show aesthetic picker
                self.logger.info(f"\n{'='*80}")
                self.logger.info("AESTHETIC CONCEPTS (Last Batch)")
                self.logger.info(f"{'='*80}")
                # Display all aesthetics with their ideas
                for idx, aesthetic in enumerate(previous_aesthetics, 1):
                    title = aesthetic.get('aesthetic_title', 'Unknown') if isinstance(aesthetic, dict) else str(aesthetic)
                    description = aesthetic.get('aesthetic_description', '') if isinstance(aesthetic, dict) else ''
                    emotional_summary = aesthetic.get('aesthetic_emotional_summary', '') if isinstance(aesthetic, dict) else ''
                    self.logger.info(f"\nCONCEPT {idx}: {title}")
                    self.logger.info(f"{'='*80}")
                    if description:
                        self.logger.info(f"Description: {description}")
                    if emotional_summary:
                        self.logger.info(f"Emotional Tone: {emotional_summary}")
                    ideas = aesthetic.get('ideas', []) if isinstance(aesthetic, dict) else []
                    if ideas:
                        self.logger.info(f"\nIdeas:")
                        for idea_idx, idea in enumerate(ideas, 1):
                            idea_title = idea.get('idea_title', idea.get('title', 'Unknown'))
                            self.logger.info(f"  {idx}.{idea_idx} - {idea_title}")
                            if 'visual_description' in idea:
                                self.logger.info(f"       {idea['visual_description']}")
                # Get user selection
                self.logger.info(f"\n{'='*80}")
                selected_idea = None
                while not selected_idea:
                    try:
                        selection_input = input("Select aesthetic and idea (e.g., 1.2 for concept 1, idea 2): ").strip()
                        parts = selection_input.split('.')
                        if len(parts) != 2:
                            self.logger.warning("Please use format: concept.idea (e.g., 1.2)")
                            continue
                        concept_idx = int(parts[0]) - 1
                        idea_idx = int(parts[1]) - 1
                        if concept_idx < 0 or concept_idx >= len(previous_aesthetics):
                            self.logger.warning(f"Concept number must be 1-{len(previous_aesthetics)}")
                            continue
                        concept = previous_aesthetics[concept_idx]
                        ideas = concept.get('ideas', []) if isinstance(concept, dict) else []
                        if not ideas:
                            self.logger.warning("This concept has no ideas!")
                            continue
                        if idea_idx < 0 or idea_idx >= len(ideas):
                            self.logger.warning(f"Idea number must be 1-{len(ideas)}")
                            continue
                        # Merge concept and idea data
                        selected_idea = ideas[idea_idx].copy()
                        if isinstance(concept, dict):
                            selected_idea['aesthetic_title'] = concept.get('aesthetic_title')
                            selected_idea['aesthetic_description'] = concept.get('aesthetic_description')
                            selected_idea['aesthetic_emotional_summary'] = concept.get('aesthetic_emotional_summary')
                    except ValueError:
                        self.logger.warning("Invalid format. Please use concept.idea (e.g., 1.2)")
                    except Exception as e:
                        self.logger.error(f"Error: {e}")
                # Update user_inputs with new selection
                self.user_inputs['selected_idea'] = selected_idea
                self.user_inputs['selected_concept'] = {
                    'aesthetic_title': selected_idea.get('aesthetic_title'),
                    'aesthetic_description': selected_idea.get('aesthetic_description'),
                    'aesthetic_emotional_summary': selected_idea.get('aesthetic_emotional_summary')
                }
                self.logger.info(f"\n✓ Selected: {selected_idea.get('aesthetic_title')} - {selected_idea.get('idea_title')}")
                # Generate scene summary for the new selection (Step 1 execution 3)
                self.logger.info("\n🔄 Generating scene summary for new selection...")
                step1_config = self.workflow['steps'][0]  # Assuming step1 is first
                executions = step1_config.get('execution', [])
                if len(executions) >= 3:
                    # Execute scene summary generation
                    scene_summary_execution = executions[2]
                    try:
                        prompt = self._construct_prompt(scene_summary_execution, step_id='step1')
                        response_format = self._get_response_format_schema(scene_summary_execution)
                        content = self.call_api(
                            prompt,
                            system_message="You are an AI that generates scene summaries based on aesthetic ideas.",
                            response_format=response_format
                        )
                        scene_summary = content.get('scene_summary', {})
                        self.user_inputs['scene_summary'] = scene_summary
                        self.logger.info("✓ Scene summary generated")
                    except Exception as e:
                        self.logger.error(f"Failed to generate scene summary: {e}")
                        self.logger.info("Continuing without scene summary...")
                # Delete step outputs from step1 onwards to restart with new selection
                self._delete_workflow_files(keep_state=True, keep_step1=False)
                # Save updated step1 output with new selection
                step1_output = {
                    'final_output': {
                        'user_inputs': {
                            'tone_selection': workflow_state.get('saved_user_selections', {}).get('tone_selection'),
                            'theme_selection': workflow_state.get('saved_user_selections', {}).get('theme_selection'),
                            'clarifiers': workflow_state.get('saved_user_selections', {}).get('clarifiers'),
                            'duration': workflow_state.get('duration')
                        },
                        'selected_idea': selected_idea,
                        'selected_concept': self.user_inputs['selected_concept'],
                        'scene_summary': self.user_inputs.get('scene_summary', {})
                    }
                }
                # Save step1 output
                step1_output_file = os.path.join(self.ws_folder, 'step_step1_output.json')
                with open(step1_output_file, 'w', encoding='utf-8') as f:
                    json.dump(step1_output, f, indent=2, ensure_ascii=False)
                self.logger.info(f"\n✓ Fallback complete! Continuing workflow from beginning with new selection...")
                # Don't delete files again below - already deleted above
                # Skip the "Double-check" section by setting a flag or just continue to restart
                # Actually, we should not run the double-check since we already handled file deletion
                # Let's just restart the workflow now
                self.logger.info(f"\n{'='*80}")
                self.logger.info("🔄 Restarting workflow from Step 1...")
                self.logger.info(f"{'='*80}\n")
                continue  # Restart the satisfaction loop (which will restart workflow)
            # Double-check all step output files are deleted before restart (safety measure)
            for step_to_check in self.workflow['steps']:
                output_to_delete = os.path.join(self.ws_folder, f"step_{step_to_check.get('step_id', 'unknown')}_output.json")
                if os.path.exists(output_to_delete):
                    try:
                        os.remove(output_to_delete)
                        self.logger.debug(f"Re-verified deletion: {os.path.basename(output_to_delete)}")
                    except Exception as e:
                        self.logger.warning(f"Could not delete {os.path.basename(output_to_delete)}: {e}")
            self.logger.info(f"\n{'='*80}")
            self.logger.info("🔄 Restarting workflow from Step 1...")
            self.logger.info(f"{'='*80}\n")
