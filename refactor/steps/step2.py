"""
Step 2: Image Prompt Generation (REFACTORED)

Generates image prompts for multiple AI models (SORA, PHOENIX, LEONARDO, MIDJOURNEY)
with support for refinement and history tracking.

REFACTORED to use core modules:
- PromptEngine for prompt construction
- APIExecutor for API calls and schema building
- SelectionHelper for user selections
- DisplayFormatter for output formatting
- RefinementMixin for refinement workflow

Original: workflow_processor.py:1000-1210, 2357-2640
"""

from typing import Dict, List, Optional, Any
import os
import json
from .base_step import BaseStep
from core.prompt_engine import PromptEngine
from core.api_executor import APIExecutor
from core.selection_helper import SelectionHelper
from core.display_formatter import DisplayFormatter
from core.refinement_mixin import RefinementMixin


class Step2(BaseStep):
    """Step 2: Image Prompt Generation with refinement support."""

    def __init__(self, *args, ask_for_refinement: bool = False, **kwargs):
        """
        Initialize Step2.

        Args:
            ask_for_refinement: If True, offer refinement options
            *args, **kwargs: Passed to BaseStep
        """
        super().__init__(*args, **kwargs)
        self.ask_for_refinement = ask_for_refinement

        # Initialize core modules
        self.prompt_engine = PromptEngine(
            resolve_reference_fn=self.resolve_reference,
            user_inputs=self.user_inputs
        )
        self.api_executor = APIExecutor(
            ai_provider=self.ai_provider,
            cancel_event=getattr(self, 'cancel_event', None)
        )
        self.selection = SelectionHelper(logger=self.logger)
        self.display = DisplayFormatter(logger=self.logger)
        self.refinement = RefinementMixin(
            selection_helper=self.selection,
            display_formatter=self.display,
            prompt_engine=self.prompt_engine,
            api_executor=self.api_executor,
            logger=self.logger
        )

    # Copied from workflow_processor.py:2357-2640 (simplified with core modules)
    def execute(self) -> bool:
        """
        Execute Step 2: Generate image prompts.

        Returns:
            bool: True if step completed successfully
        """
        self.display.print_header("STEP 2: IMAGE PROMPT GENERATION")

        # Get execution config
        execution = self.step_config['execution'][0]

        # Build prompt using PromptEngine
        prompt = self.prompt_engine.build_prompt(execution, current_step_id=self.step_id)

        # DEBUG: Log the prompt being sent
        self.logger.debug("\n" + "="*80)
        self.logger.debug("DEBUG: Prompt being sent to AI:")
        self.logger.debug("="*80)
        # Only show first 1000 chars to avoid overwhelming the console
        prompt_preview = prompt[:1000] + "...(truncated)" if len(prompt) > 1000 else prompt
        self.logger.debug(prompt_preview)
        self.logger.debug("="*80 + "\n")

        # Build response format schema using APIExecutor
        response_format = self._build_response_format(execution)

        # Execute API call
        system_message = "You are an AI that processes JSON requests to generate or refine image generation prompts. Parse the JSON request and respond with a JSON object containing the requested prompts."

        content = self.api_executor.execute(
            prompt=prompt,
            system_message=system_message,
            response_format=response_format
        )

        # Store in user_inputs
        self.user_inputs['api_response'] = content
        self.user_inputs['execution'] = [content]

        # Display prompts using DisplayFormatter
        if 'prompts' in content:
            self.display.print_prompts(
                prompts=content['prompts'],
                title="IMAGE GENERATION PROMPTS",
                show_char_count=True
            )

            # Save output
            step_output = self.construct_step_output()
            self.save_step_output(step_output, clear_cache=True)

            # Always offer refinement (loop until satisfied)
            while True:
                self.logger.info("\nWould you like to refine any prompts?")
                refine = input("Press 'r' to refine, or Enter to continue: ").strip().lower()

                if refine != 'r':
                    break

                step_output = self.load_step_output('step2')
                if self._refine_prompts(step_output):
                    self.display.print_success("\n✓ Prompts updated successfully!")
                    # Reload and display
                    updated_output = self.load_step_output('step2')
                    updated_prompts = updated_output.get('final_output', {}).get('prompts', {})
                    self.display.print_prompts(
                        prompts=updated_prompts,
                        title="UPDATED IMAGE GENERATION PROMPTS",
                        show_char_count=True
                    )
                else:
                    break

            # Ask user to continue to next step
            self.logger.info("\n" + "="*80)
            while True:
                ready = input("Press Enter to continue to Step 3, or 'q' to quit: ").strip().lower()
                if ready == 'q':
                    self.logger.info("\n👋 Exiting workflow...")
                    import sys
                    sys.exit(0)
                elif ready == '':
                    break
                else:
                    self.logger.warning("Please press Enter to continue or 'q' to quit")

        return True

    # Simplified using APIExecutor.build_prompts_schema_with_limits()
    # Copied from workflow_processor.py:4981-5077
    def _build_response_format(self, execution: Dict) -> Optional[Dict]:
        """
        Build response format schema with maxLength constraints.

        Args:
            execution: Execution configuration

        Returns:
            JSON schema dict or None
        """
        prompt_structure = execution.get('prompt_structure', {})

        if 'models' not in prompt_structure:
            return None

        models = prompt_structure['models']

        # Filter to only the models we care about
        model_keys = ["SORA_2_A", "SORA_1_A", "PHOENIX_1_0_A", "LEONARDO_ANIME_XL_A", "MIDJOURNEY_A", "MIDJOURNEY_B"]
        available_models = {k: v for k, v in models.items() if k in model_keys}

        # Use APIExecutor helper to build schema
        return self.api_executor.build_prompts_schema_with_limits(
            model_configs=available_models,
            selected_models=list(available_models.keys())
        )

    # Refactored using RefinementMixin
    # Copied from workflow_processor.py:1000-1104
    def _refine_prompts(self, step_output: Dict) -> bool:
        """
        Refine specific prompts with user feedback.

        Args:
            step_output: Current step output

        Returns:
            bool: True if refinement was performed, False if cancelled
        """
        final_output = step_output.get('final_output', {})
        current_prompts = final_output.get('prompts', {})

        if not current_prompts:
            self.display.print_error("No prompts found to refine")
            return False

        # Get refinement history
        refinement_history = self.refinement.get_refinement_history(step_output)

        # Get character limits from workflow config
        character_limits = self._extract_character_limits()

        # Build response format for refinement
        # Only include models that exist in current_prompts
        response_format = self._build_refinement_response_format(
            model_keys=list(current_prompts.keys()),
            character_limits=character_limits
        )

        # Use RefinementMixin for the entire refinement workflow
        result = self.refinement.refine_with_selection(
            current_data=current_prompts,
            refinement_history=refinement_history,
            available_keys=list(current_prompts.keys()),
            task_description="Image Generation Prompts",
            system_message="You are an AI that refines image generation prompts based on user feedback. You will see the full history of changes and must generate improved prompts that incorporate the requested modifications.",
            character_limits=character_limits,
            response_format=response_format,
            allow_all=True
        )

        if not result:
            return False

        # Update step output with refined data
        final_output['prompts'] = result['data']
        step_output['final_output'] = final_output

        # Add history entry
        self.refinement.add_history_entry(step_output, result['history_entry'])

        # Save updated output
        output_file = os.path.join(self.ws_folder, "step_step2_output.json")
        with open(output_file, 'w', encoding='utf-8') as f:
            json.dump(step_output, f, indent=2, ensure_ascii=False)

        # Clear cache
        if 'step2' in self.step_outputs_cache:
            del self.step_outputs_cache['step2']

        return True

    def _extract_character_limits(self) -> Dict[str, int]:
        """
        Extract character limits from workflow configuration.

        Returns:
            Dict of {model_key: max_length}
        """
        try:
            step2_config = next((s for s in self.workflow['steps'] if s['step_id'] == 'step2'), None)
            if step2_config and 'execution' in step2_config and len(step2_config['execution']) > 0:
                models = step2_config['execution'][0].get('prompt_structure', {}).get('models', {})
                return self.api_executor.extract_character_limits(models, list(models.keys()))
        except Exception:
            pass
        return {}

    def _build_refinement_response_format(
        self,
        model_keys: List[str],
        character_limits: Dict[str, int]
    ) -> Dict:
        """
        Build response format for refinement API call.

        Args:
            model_keys: List of model keys being refined
            character_limits: Dict of {model_key: max_length}

        Returns:
            JSON schema dict
        """
        properties = {}
        for key in model_keys:
            prop = {"type": "string"}
            if key in character_limits:
                prop["maxLength"] = character_limits[key]
            properties[key] = prop

        return self.api_executor.build_simple_schema(
            schema_name="image_prompts_refinement",
            properties=properties,
            required=model_keys
        )
