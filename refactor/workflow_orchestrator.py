"""
Workflow Orchestrator

Main controller that loads workflow definition and executes steps in order.

Copied from workflow_processor.py:181-5312 (refactored)
"""

import json
import os
import threading
from typing import Dict, Any, Optional, Tuple, List
from steps import Step1, Step2, Step3, Step4, Step5, Step6, Step7, Step8
from utils import start_keyboard_listener


class WorkflowOrchestrator:
    """
    Main workflow orchestrator that executes steps in sequence.

    Handles:
    - Workflow definition loading
    - Shared state management (user_inputs, cache)
    - Step instantiation and execution
    - Cancellation support
    """

    # Step class mapping
    STEP_CLASSES = {
        'step1': Step1,
        'step2': Step2,
        'step3': Step3,
        'step4': Step4,
        'step5': Step5,
        'step6': Step6,
        'step7': Step7,
        'step8': Step8
    }

    def __init__(
        self,
        workflow_file: str,
        project_folder: str,
        ai_provider: Any,
        logger: Any,
        ask_for_refinement: bool = False
    ):
        """
        Initialize the workflow orchestrator.

        Args:
            workflow_file: Path to workflow.json
            project_folder: Path to project output folder
            ai_provider: AI provider instance (OpenAI/Claude)
            logger: Logger instance
            ask_for_refinement: If True, offer refinement options for steps 2, 3, 6
        """
        self.workflow_file = workflow_file
        self.project_folder = project_folder
        self.ai_provider = ai_provider
        self.logger = logger
        self.ask_for_refinement = ask_for_refinement

        # Load workflow
        self.workflow = self._load_workflow()

        # Create project folder and workspace folder recursively
        if not os.path.exists(project_folder):
            logger.info(f"Creating project folder: {project_folder}")
        os.makedirs(project_folder, exist_ok=True)

        self.ws_folder = os.path.join(project_folder, "ws")
        if not os.path.exists(self.ws_folder):
            logger.info(f"Creating workspace folder: {self.ws_folder}")
        os.makedirs(self.ws_folder, exist_ok=True)

        # Shared state
        self.user_inputs = {}
        self.step_outputs_cache = {}

        # Initialize workflow state (duration, etc.)
        self._initialize_workflow_state()

        # Cancellation support
        self.cancel_requested = threading.Event()
        self._keyboard_listener = None

    def _load_workflow(self) -> Dict:
        """Load and parse workflow definition."""
        try:
            with open(self.workflow_file, 'r', encoding='utf-8') as f:
                workflow = json.load(f)

            # Store file path in workflow for relative path resolution
            workflow['_file_path'] = self.workflow_file

            self.logger.info(f"✓ Loaded workflow from {self.workflow_file}")
            return workflow

        except FileNotFoundError:
            self.logger.error(f"Workflow file not found: {self.workflow_file}")
            raise
        except json.JSONDecodeError as e:
            self.logger.error(f"Invalid JSON in workflow file: {e}")
            raise

    def _initialize_workflow_state(self) -> None:
        """Initialize workflow state by asking for duration and other global settings."""
        # Check if workflow state already exists
        state_file = os.path.join(self.ws_folder, "workflow_state.json")

        try:
            if os.path.exists(state_file):
                with open(state_file, 'r', encoding='utf-8') as f:
                    state = json.load(f)
                    self.logger.info("Loaded existing workflow state")
                    # Merge state into user_inputs
                    if 'duration' in state:
                        self.user_inputs['duration'] = state['duration']
                    return
        except Exception as e:
            self.logger.warning(f"Could not load workflow state: {e}")

        # No existing state - ask for duration
        duration_options = self.workflow.get('durations', [30])

        if isinstance(duration_options[0], dict):
            # New format: array of objects with value and sentences_per_paragraph
            duration_values = [d['value'] for d in duration_options]
        else:
            # Legacy format: array of numbers
            duration_values = duration_options

        self.logger.info(f"\nAvailable durations: {duration_values}")
        while True:
            try:
                duration_value = int(input("Select duration (in seconds): "))
                if duration_value in duration_values:
                    # Store the full duration object or value
                    if isinstance(duration_options[0], dict):
                        duration_obj = next(d for d in duration_options if d['value'] == duration_value)
                        self.user_inputs['duration'] = duration_obj
                    else:
                        self.user_inputs['duration'] = duration_value
                    break
                self.logger.warning(f"Invalid duration. Please choose from: {duration_values}")
            except ValueError:
                self.logger.error("Please enter a valid number")

        # Save state
        try:
            state = {'duration': self.user_inputs['duration']}
            with open(state_file, 'w', encoding='utf-8') as f:
                json.dump(state, f, indent=2, ensure_ascii=False)
            self.logger.info("Workflow state saved")
        except Exception as e:
            self.logger.warning(f"Could not save workflow state: {e}")

    def run(self) -> bool:
        """
        Execute the workflow.

        Returns:
            bool: True if workflow completed successfully
        """
        try:
            # Start keyboard listener for Ctrl+Q cancellation
            self._keyboard_listener = start_keyboard_listener(
                self.cancel_requested,
                self.logger
            )

            # Display workflow info
            self.logger.info(f"\n{'='*80}")
            self.logger.info(f"STARTING WORKFLOW")
            self.logger.info(f"{'='*80}")
            self.logger.info(f"Project folder: {self.project_folder}")
            self.logger.info(f"Workspace folder: {self.ws_folder}")
            self.logger.info(f"Steps: {len(self.workflow.get('steps', []))}")

            # Workflow execution loop (allows restarting from fallback)
            while True:
                # Execute each step
                steps = self.workflow.get('steps', [])
                restart_workflow = False

                for step_config in steps:
                    # Check for cancellation
                    if self.cancel_requested.is_set():
                        self.logger.warning("\n⚠️  Workflow cancelled by user")
                        return False

                    # Ask if user is ready to proceed (only for new steps, not when resuming)
                    step_id = step_config['step_id']
                    output_file = os.path.join(self.ws_folder, f"step_{step_id}_output.json")

                    if not os.path.exists(output_file):
                        # Step not yet completed - ask user and execute
                        self.logger.info(f"\n{'='*80}")
                        self.logger.info(f"Ready to proceed to {step_id}?")
                        self.logger.info(f"{'='*80}")

                        while True:
                            ready = input("\nPress Enter to continue, or 'q' to quit: ").strip().lower()
                            if ready == 'q':
                                self.logger.info("\n👋 Exiting workflow...")
                                return False
                            elif ready == '':
                                break
                            else:
                                self.logger.warning("Please press Enter to continue or 'q' to quit")

                        # Execute step
                        success = self._execute_step(step_config)
                        if not success:
                            self.logger.error(f"Step {step_config['step_id']} failed")
                            return False
                    else:
                        # Step already completed - skip execution
                        self.logger.debug(f"Skipping {step_id} - output file already exists")
                        success = True

                    # Offer fallback to Step 1 AFTER Step 3 completes
                    # (Only after step 3 because that's when user has seen all prompts and can decide)
                    if step_id == 'step3':
                        fallback_option = self.offer_step1_fallback(step_id)

                        if fallback_option:
                            # Execute fallback
                            should_restart = self.execute_step1_fallback(fallback_option, step_id)

                            if should_restart:
                                # Restart workflow from Step 1
                                self.logger.info("\n🔄 Restarting workflow loop from Step 1...")
                                restart_workflow = True
                                break

                            # If option 3 was chosen and completed successfully, continue to next step
                            # The step outputs have been updated, so just continue

                # Check if we need to restart
                if restart_workflow:
                    continue  # Restart the while loop

                # If we get here, workflow completed successfully
                break

            # Workflow completed
            self.logger.info(f"\n{'='*80}")
            self.logger.info("✓ WORKFLOW COMPLETED SUCCESSFULLY")
            self.logger.info(f"{'='*80}\n")
            return True

        except KeyboardInterrupt:
            self.logger.warning("\n⚠️  Workflow cancelled by user (Ctrl+Q)")
            return False
        except Exception as e:
            self.logger.error(f"\n❌ Workflow failed with error: {e}")
            raise

    def _execute_step(self, step_config: Dict) -> bool:
        """
        Execute a single step.

        Args:
            step_config: Step configuration from workflow

        Returns:
            bool: True if step completed successfully
        """
        step_id = step_config['step_id']
        step_class = self.STEP_CLASSES.get(step_id)

        if not step_class:
            self.logger.error(f"Unknown step: {step_id}")
            return False

        # Check if step output already exists (resume logic)
        output_file = os.path.join(self.ws_folder, f"step_{step_id}_output.json")
        if os.path.exists(output_file):
            # Try to load and validate the existing output
            try:
                with open(output_file, 'r', encoding='utf-8') as f:
                    output = json.load(f)

                # Validate that output is complete
                is_valid, validation_message = self._validate_step_output_completeness(step_id, step_config, output)

                if is_valid:
                    self.logger.info(f"\n✓ Found complete output for {step_id}")
                    while True:
                        choice = input("Resume from existing output? (y=yes/skip, n=re-run from scratch): ").strip().lower()
                        if choice in ['y', 'yes']:
                            # Load existing output and skip execution
                            self.step_outputs_cache[step_id] = output
                            self.logger.info(f"✓ Loaded existing output for {step_id}, skipping execution")

                            # Restore data from the output back into shared state
                            # This is important for steps that depend on previous step data
                            restored_keys = []
                            if 'final_output' in output:
                                final_output = output['final_output']

                                # For step1: restore all user inputs, selected_idea, scene_summary
                                if step_id == 'step1':
                                    if 'user_inputs' in final_output:
                                        for key, value in final_output['user_inputs'].items():
                                            if key not in self.user_inputs:
                                                self.user_inputs[key] = value
                                                # Also store with user_selected_ prefix
                                                self.user_inputs[f'user_selected_{key}'] = value
                                                restored_keys.append(key)

                                    # Restore selected_idea and scene_summary
                                    if 'selected_idea' in final_output:
                                        self.user_inputs['selected_idea'] = final_output['selected_idea']
                                        restored_keys.append('selected_idea')
                                    if 'scene_summary' in final_output:
                                        self.user_inputs['scene_summary'] = final_output['scene_summary']
                                        restored_keys.append('scene_summary')

                                # For other steps: restore any user-selected data
                                else:
                                    # Restore any fields that might be needed by subsequent steps
                                    for key, value in final_output.items():
                                        if key not in self.user_inputs and not key.startswith('_'):
                                            self.user_inputs[key] = value
                                            restored_keys.append(key)

                            if restored_keys:
                                self.logger.info(f"  Restored data: {', '.join(restored_keys)}")

                            return True
                        elif choice in ['n', 'no']:
                            self.logger.info(f"Re-running {step_id} from scratch")
                            break
                        else:
                            self.logger.warning("Please enter 'y' or 'n'")
                else:
                    # Output is incomplete or corrupted
                    self.logger.warning(f"\n⚠️  Found incomplete/corrupted output for {step_id}")
                    self.logger.warning(f"   Reason: {validation_message}")
                    self.logger.info(f"   Re-running {step_id} from scratch automatically...")

            except json.JSONDecodeError as e:
                self.logger.warning(f"\n⚠️  Found corrupted output file for {step_id} (invalid JSON)")
                self.logger.info(f"   Re-running {step_id} from scratch automatically...")
            except Exception as e:
                self.logger.warning(f"\n⚠️  Error loading output for {step_id}: {e}")
                self.logger.info(f"   Re-running {step_id} from scratch automatically...")

        # Create step instance with shared state
        step_kwargs = {
            'step_id': step_id,
            'step_config': step_config,
            'workflow': self.workflow,
            'user_inputs': self.user_inputs,
            'step_outputs_cache': self.step_outputs_cache,
            'ws_folder': self.ws_folder,
            'project_folder': self.project_folder,
            'ai_provider': self.ai_provider,
            'logger': self.logger
        }

        # Add ask_for_refinement for steps that support it
        if step_id in ['step2', 'step3', 'step6']:
            step_kwargs['ask_for_refinement'] = self.ask_for_refinement

        step = step_class(**step_kwargs)

        # Pass cancel_event to step
        step.cancel_event = self.cancel_requested

        # Execute step
        try:
            return step.execute()
        except KeyboardInterrupt:
            # Re-raise to be caught by run()
            raise
        except Exception as e:
            self.logger.error(f"Error executing step {step_id}: {e}")
            raise

    def _validate_step_output_completeness(self, step_id: str, step_config: Dict, output: Dict) -> Tuple[bool, str]:
        """
        Validate that a step output file is complete and not corrupted.

        Args:
            step_id: Step identifier
            step_config: Step configuration from workflow
            output: Loaded output data

        Returns:
            Tuple of (is_valid: bool, message: str)
        """
        # Check basic structure
        if 'final_output' not in output:
            return False, "Missing 'final_output' key"

        final_output = output['final_output']

        # Check against output contract if it exists
        if 'output_contract' in step_config:
            contract = step_config['output_contract']
            if 'final_output' in contract:
                required_fields = contract['final_output'].get('required', [])

                for field in required_fields:
                    if field not in final_output:
                        return False, f"Missing required field in final_output: '{field}'"

                    # Basic check for nested objects
                    if isinstance(final_output[field], dict):
                        field_contract = contract['final_output']['properties'].get(field, {})
                        nested_required = field_contract.get('required', [])

                        for nested_field in nested_required:
                            if nested_field not in final_output[field]:
                                return False, f"Missing required nested field: '{field}.{nested_field}'"

        # All checks passed
        return True, "Output is complete"

    def offer_step1_fallback(self, current_step_id: str) -> Optional[str]:
        """
        Offer fallback to Step 1 with 3 options.

        Args:
            current_step_id: ID of the current step (e.g., 'step2', 'step3')

        Returns:
            Optional[str]: 'option1', 'option2', 'option3', or None (continue without fallback)
        """
        self.logger.info(f"\n{'='*80}")
        self.logger.info("FALLBACK TO STEP 1 OPTIONS")
        self.logger.info(f"{'='*80}")
        self.logger.info("  1. Start from beginning (re-select tone, theme, duration, generate NEW aesthetics)")
        self.logger.info("  2. Start of aesthetic selection (keep settings, generate NEW aesthetics)")
        self.logger.info("  3. End of aesthetic selection (keep settings, pick from LAST batch)")
        self.logger.info("  n. No, continue to Step 4 (use current prompts)")
        self.logger.info(f"{'='*80}")

        while True:
            choice = input("\nYour choice (1/2/3/n): ").strip().lower()
            if choice == '1':
                return 'option1'
            elif choice == '2':
                return 'option2'
            elif choice == '3':
                return 'option3'
            elif choice == 'n':
                return None
            else:
                self.logger.warning("Please enter 1, 2, 3, or n")

    def execute_step1_fallback(self, option: str, current_step_id: str) -> bool:
        """
        Execute the chosen fallback option.

        Args:
            option: 'option1', 'option2', or 'option3'
            current_step_id: Current step ID for determining which outputs to delete

        Returns:
            bool: True to restart workflow from Step 1, False to continue normally
        """
        if option == 'option1':
            # Option 1: Delete everything, restart from Step 1 execution step 1 (user selections)
            self.logger.info("\n🗑️  Option 1: Starting from beginning (deleting all outputs)...")

            # Delete all step outputs
            self._delete_step_outputs(['step1', 'step2', 'step3', 'step4', 'step5', 'step6', 'step7', 'step8'])

            # Clear user selections (will re-ask for tone, theme, etc.)
            keys_to_clear = ['tone_selection', 'theme_selection', 'clarifiers',
                           'selected_idea', 'selected_concept', 'scene_summary']
            for key in keys_to_clear:
                self.user_inputs.pop(key, None)

            self.logger.info("🔄 Restarting workflow from Step 1...")
            return True

        elif option == 'option2':
            # Option 2: Keep user selections, regenerate NEW aesthetics
            self.logger.info("\n🗑️  Option 2: Keeping settings, generating NEW aesthetics...")

            # Delete all step outputs
            self._delete_step_outputs(['step1', 'step2', 'step3', 'step4', 'step5', 'step6', 'step7', 'step8'])

            # Clear aesthetic selection but keep tone/theme/clarifiers
            self.user_inputs.pop('selected_idea', None)
            self.user_inputs.pop('selected_concept', None)
            self.user_inputs.pop('scene_summary', None)

            self.logger.info("🔄 Restarting from aesthetic generation (Step 1, execution 2)...")
            return True

        elif option == 'option3':
            # Option 3: Load LAST aesthetics, show picker
            self.logger.info("\n📋 Option 3: Loading last aesthetic batch...")

            # Load last aesthetics from workflow_state.json
            workflow_state = self._load_workflow_state_file()
            if not workflow_state or 'previous_aesthetics' not in workflow_state:
                self.logger.error("❌ No previous aesthetics found in workflow state!")
                self.logger.info("   Please use Option 2 to generate new aesthetics.")
                return False

            previous_aesthetics = workflow_state['previous_aesthetics']
            if not previous_aesthetics:
                self.logger.error("❌ Previous aesthetics list is empty!")
                self.logger.info("   Please use Option 2 to generate new aesthetics.")
                return False

            # Delete outputs from current step onwards
            steps_to_delete = []
            found_current = False
            for step_config in self.workflow.get('steps', []):
                step_id = step_config['step_id']
                if found_current or step_id == current_step_id:
                    found_current = True
                    steps_to_delete.append(step_id)

            if steps_to_delete:
                self._delete_step_outputs(steps_to_delete)

            # Clear aesthetic selection
            self.user_inputs.pop('selected_idea', None)
            self.user_inputs.pop('selected_concept', None)
            self.user_inputs.pop('scene_summary', None)

            # Show aesthetic picker with last batch
            selected = self._show_aesthetic_picker(previous_aesthetics)

            if selected is None:
                self.logger.warning("No selection made, continuing with current state")
                return False

            # Store selected idea and concept
            self.user_inputs['selected_idea'] = selected
            self.user_inputs['selected_concept'] = {
                'aesthetic_title': selected.get('aesthetic_title'),
                'aesthetic_description': selected.get('aesthetic_description'),
                'aesthetic_emotional_summary': selected.get('aesthetic_emotional_summary')
            }

            # Generate scene summary for the new selection (Step 1 execution 3)
            self.logger.info("\n🔄 Generating scene summary for new selection...")
            success = self._generate_scene_summary_for_selection()

            if not success:
                self.logger.error("Failed to generate scene summary")
                return False

            # Save updated Step 1 output
            self._save_step1_output_after_fallback()

            self.logger.info(f"\n✓ Fallback complete! Selected: {selected.get('aesthetic_title')} - {selected.get('idea_title')}")
            self.logger.info(f"   Continuing workflow from {current_step_id}...")

            # Don't restart workflow, just continue from current step
            return False

        return False

    def _delete_step_outputs(self, step_ids: List[str]) -> None:
        """Delete output files for specified steps."""
        for step_id in step_ids:
            output_file = os.path.join(self.ws_folder, f"step_{step_id}_output.json")
            if os.path.exists(output_file):
                os.remove(output_file)
                self.logger.debug(f"Deleted: {output_file}")
                # Clear from cache
                self.step_outputs_cache.pop(step_id, None)

    def _load_workflow_state_file(self) -> Optional[Dict]:
        """Load workflow_state.json if it exists."""
        import json
        state_file = os.path.join(self.ws_folder, "workflow_state.json")
        try:
            if os.path.exists(state_file):
                with open(state_file, 'r', encoding='utf-8') as f:
                    return json.load(f)
        except Exception as e:
            self.logger.warning(f"Could not load workflow state: {e}")
        return None

    def _show_aesthetic_picker(self, aesthetics: List[Dict]) -> Optional[Dict]:
        """
        Show aesthetic concepts and let user pick one.

        Args:
            aesthetics: List of aesthetic concept objects

        Returns:
            Selected idea dict or None
        """
        from core.selection_helper import SelectionHelper
        from core.display_formatter import DisplayFormatter

        selection = SelectionHelper(logger=self.logger)
        display = DisplayFormatter(logger=self.logger)

        # Display aesthetics table
        display.print_header("AESTHETIC CONCEPTS (Last Batch)")

        # Format for display
        for idx, concept in enumerate(aesthetics, 1):
            self.logger.info(f"\n{'='*80}")
            self.logger.info(f"CONCEPT {idx}: {concept.get('aesthetic_title', 'Unknown')}")
            self.logger.info(f"{'='*80}")
            self.logger.info(f"Description: {concept.get('aesthetic_description', 'N/A')}")
            self.logger.info(f"Emotional Tone: {concept.get('aesthetic_emotional_summary', 'N/A')}")

            ideas = concept.get('ideas', [])
            if ideas:
                self.logger.info(f"\nIdeas:")
                for idea_idx, idea in enumerate(ideas, 1):
                    self.logger.info(f"  {idx}.{idea_idx} - {idea.get('idea_title', 'Unknown')}")
                    if 'visual_description' in idea:
                        self.logger.info(f"       {idea['visual_description']}")

        # Get selection
        self.logger.info(f"\n{'='*80}")
        while True:
            selection_input = input("Select aesthetic and idea (e.g., 1.2 for concept 1, idea 2): ").strip()

            try:
                parts = selection_input.split('.')
                if len(parts) != 2:
                    self.logger.warning("Please use format: concept.idea (e.g., 1.2)")
                    continue

                concept_idx = int(parts[0]) - 1
                idea_idx = int(parts[1]) - 1

                if concept_idx < 0 or concept_idx >= len(aesthetics):
                    self.logger.warning(f"Concept number must be 1-{len(aesthetics)}")
                    continue

                concept = aesthetics[concept_idx]
                ideas = concept.get('ideas', [])

                if idea_idx < 0 or idea_idx >= len(ideas):
                    self.logger.warning(f"Idea number must be 1-{len(ideas)}")
                    continue

                # Merge concept and idea data
                selected_idea = ideas[idea_idx].copy()
                selected_idea['aesthetic_title'] = concept.get('aesthetic_title')
                selected_idea['aesthetic_description'] = concept.get('aesthetic_description')
                selected_idea['aesthetic_emotional_summary'] = concept.get('aesthetic_emotional_summary')

                return selected_idea

            except ValueError:
                self.logger.warning("Invalid format. Please use concept.idea (e.g., 1.2)")
            except Exception as e:
                self.logger.error(f"Error: {e}")

    def _generate_scene_summary_for_selection(self) -> bool:
        """Generate scene summary for the newly selected idea (Step 1 execution 3)."""
        from steps import Step1
        from core.prompt_engine import PromptEngine
        from core.api_executor import APIExecutor

        # Find Step 1 config
        step1_config = None
        for step_config in self.workflow.get('steps', []):
            if step_config['step_id'] == 'step1':
                step1_config = step_config
                break

        if not step1_config:
            self.logger.error("Could not find Step 1 configuration")
            return False

        # Find execution 3 (scene summary generation)
        executions = step1_config.get('execution', [])
        if len(executions) < 3:
            self.logger.warning("Step 1 does not have scene summary generation")
            return True  # Not all workflows have this

        scene_summary_execution = executions[2]  # 0-indexed, so execution 3 is index 2

        # Create Step1 instance
        step1 = Step1(
            step_id='step1',
            step_config=step1_config,
            workflow=self.workflow,
            user_inputs=self.user_inputs,
            step_outputs_cache=self.step_outputs_cache,
            ws_folder=self.ws_folder,
            project_folder=self.project_folder,
            ai_provider=self.ai_provider,
            logger=self.logger
        )

        # Create resolve_reference function for Step1
        resolve_fn = step1.resolve_reference

        # Create PromptEngine and APIExecutor
        prompt_engine = PromptEngine(
            resolve_reference_fn=resolve_fn,
            user_inputs=self.user_inputs
        )
        api_executor = APIExecutor(
            ai_provider=self.ai_provider,
            cancel_event=getattr(self, 'cancel_requested', None)
        )

        # Execute scene summary generation
        step1._handle_scene_summary_generation(
            scene_summary_execution,
            prompt_engine,
            api_executor
        )

        return True

    def _save_step1_output_after_fallback(self) -> None:
        """Save Step 1 output after fallback selection."""
        from steps import Step1

        # Find Step 1 config
        step1_config = None
        for step_config in self.workflow.get('steps', []):
            if step_config['step_id'] == 'step1':
                step1_config = step_config
                break

        if not step1_config:
            return

        # Create Step1 instance
        step1 = Step1(
            step_id='step1',
            step_config=step1_config,
            workflow=self.workflow,
            user_inputs=self.user_inputs,
            step_outputs_cache=self.step_outputs_cache,
            ws_folder=self.ws_folder,
            project_folder=self.project_folder,
            ai_provider=self.ai_provider,
            logger=self.logger
        )

        # Construct and save output
        step_output = step1.construct_step_output()
        step1.save_step_output(step_output, clear_cache=True)

    def cleanup(self):
        """Clean up resources."""
        # Stop keyboard listener if running
        if self._keyboard_listener:
            try:
                self._keyboard_listener.stop()
            except:
                pass
