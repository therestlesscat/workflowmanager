"""
Integration tests for full workflow execution.

These tests run the entire workflow end-to-end with mocked external dependencies
to catch integration issues that unit tests miss.
"""

import pytest
import json
import os
import tempfile
import shutil
from unittest.mock import Mock, patch, MagicMock
from datetime import datetime


class TestWorkflowIntegration:
    """Integration tests that run full workflow with mocked dependencies."""

    @pytest.fixture
    def temp_project_folder(self):
        """Create a temporary project folder."""
        temp_dir = tempfile.mkdtemp()
        yield temp_dir
        # Cleanup
        shutil.rmtree(temp_dir, ignore_errors=True)

    @pytest.fixture
    def mock_ai_provider(self):
        """Create a mock AI provider."""
        provider = Mock()

        # Mock aesthetic concept generation response
        aesthetic_response = {
            "aesthetic_concepts": [
                {
                    "aesthetic_title": "Peaceful Morning",
                    "aesthetic_description": "Soft light and gentle atmosphere",
                    "aesthetic_emotional_summary": "Calm and centered",
                    "ideas": [
                        {
                            "title": "Tea Ceremony",
                            "visual_description": "Steam rising from cup",
                            "emotional_summary": "Meditative focus",
                            "camera_framing": "Close-up",
                            "lighting_palette": "Warm morning light",
                            "motion_emphasis": "Steam drift",
                            "loopability": True
                        }
                    ]
                }
            ]
        }

        provider.call_api.return_value = json.dumps(aesthetic_response)
        return provider

    @pytest.fixture
    def mock_workflow_file(self, temp_project_folder):
        """Create a minimal test workflow.json."""
        workflow = {
            "name": "Test Workflow",
            "durations": [
                {"value": 15, "sentences_per_paragraph": 2},
                {"value": 30, "sentences_per_paragraph": 3}
            ],
            "steps": [
                {
                    "step_id": "step1",
                    "execution": [
                        {
                            "type": "user_input",
                            "goal": "Test user input",
                            "user_input_parameters": {
                                "tone_selection": {
                                    "is_multiple": True,
                                    "options": [
                                        {"id": 1, "label": "Peaceful", "description": "Calm mood"},
                                        {"id": 2, "label": "Energetic", "description": "High energy"}
                                    ]
                                },
                                "theme_selection": {
                                    "options": [
                                        {"id": 1, "label": "Mindfulness", "description": "Focus and presence"}
                                    ]
                                },
                                "clarifiers": [
                                    {
                                        "parameter": "brightness_level",
                                        "options": [
                                            {"id": 1, "label": "Bright Morning", "description": "High light"}
                                        ]
                                    }
                                ]
                            }
                        }
                    ],
                    "output_mapping": {
                        "user_inputs.tone_selection": "user_selected_tone_selection",
                        "user_inputs.theme_selection": "user_selected_theme_selection",
                        "user_inputs.clarifiers": "user_selected_clarifiers",
                        "user_inputs.duration": "duration"
                    },
                    "output_contract": {
                        "final_output": {
                            "type": "object",
                            "properties": {
                                "user_inputs": {
                                    "type": "object",
                                    "properties": {
                                        "tone_selection": {"type": "array"},
                                        "theme_selection": {"type": "string"},
                                        "clarifiers": {"type": "array"},
                                        "duration": {"type": "object"}
                                    },
                                    "required": ["tone_selection", "theme_selection", "clarifiers"]
                                }
                            },
                            "required": ["user_inputs"]
                        }
                    }
                }
            ]
        }

        workflow_path = os.path.join(temp_project_folder, "test_workflow.json")
        with open(workflow_path, 'w') as f:
            json.dump(workflow, f)

        return workflow_path

    @pytest.fixture
    def mock_logger(self):
        """Create a mock logger."""
        logger = Mock()
        logger.info = Mock()
        logger.warning = Mock()
        logger.error = Mock()
        logger.debug = Mock()
        return logger

    def test_workflow_initialization_asks_for_duration(
        self,
        mock_workflow_file,
        temp_project_folder,
        mock_ai_provider,
        mock_logger
    ):
        """Test that workflow initialization asks for duration."""
        from workflow_orchestrator import WorkflowOrchestrator

        # Mock duration input
        with patch('builtins.input', return_value='30'):
            orchestrator = WorkflowOrchestrator(
                workflow_file=mock_workflow_file,
                project_folder=temp_project_folder,
                ai_provider=mock_ai_provider,
                logger=mock_logger,
                ask_for_refinement=False
            )

        # Verify duration was stored
        assert 'duration' in orchestrator.user_inputs
        assert orchestrator.user_inputs['duration']['value'] == 30

    def test_step1_user_input_execution(
        self,
        mock_workflow_file,
        temp_project_folder,
        mock_ai_provider,
        mock_logger
    ):
        """Test Step1 user input handling with all three storage locations."""
        from workflow_orchestrator import WorkflowOrchestrator
        from steps.step1 import Step1

        # Mock all user inputs
        input_sequence = [
            '30',  # duration
            '1,2',  # tone_selection (multiple)
            '1',    # theme_selection
            '1',    # clarifiers - brightness_level
            ''      # Press Enter to continue to Step 2
        ]

        with patch('builtins.input', side_effect=input_sequence):
            orchestrator = WorkflowOrchestrator(
                workflow_file=mock_workflow_file,
                project_folder=temp_project_folder,
                ai_provider=mock_ai_provider,
                logger=mock_logger,
                ask_for_refinement=False
            )

            # Get step1 configuration
            step_config = orchestrator.workflow['steps'][0]

            # Create Step1 instance
            step1 = Step1(
                step_id='step1',
                step_config=step_config,
                workflow=orchestrator.workflow,
                user_inputs=orchestrator.user_inputs,
                step_outputs_cache=orchestrator.step_outputs_cache,
                ws_folder=orchestrator.ws_folder,
                project_folder=orchestrator.project_folder,
                ai_provider=mock_ai_provider,
                logger=mock_logger
            )

            # Execute step1
            success = step1.execute()

            # Verify success
            assert success == True

            # Verify data is stored in THREE places
            # 1. Direct storage
            assert 'tone_selection' in orchestrator.user_inputs
            assert 'theme_selection' in orchestrator.user_inputs
            assert 'clarifiers' in orchestrator.user_inputs

            # 2. Nested user_inputs structure (for contract)
            assert 'user_inputs' in orchestrator.user_inputs
            assert 'tone_selection' in orchestrator.user_inputs['user_inputs']
            assert 'theme_selection' in orchestrator.user_inputs['user_inputs']
            assert 'clarifiers' in orchestrator.user_inputs['user_inputs']

            # 3. user_selected_ prefix (for prompt templates)
            assert 'user_selected_tone_selection' in orchestrator.user_inputs
            assert 'user_selected_theme_selection' in orchestrator.user_inputs
            assert 'user_selected_clarifiers' in orchestrator.user_inputs

            # Verify output file was created
            output_file = os.path.join(orchestrator.ws_folder, 'step_step1_output.json')
            assert os.path.exists(output_file)

            # Verify output structure matches contract
            with open(output_file, 'r') as f:
                output = json.load(f)

            assert 'final_output' in output
            assert 'user_inputs' in output['final_output']
            assert 'tone_selection' in output['final_output']['user_inputs']
            assert 'theme_selection' in output['final_output']['user_inputs']
            assert 'clarifiers' in output['final_output']['user_inputs']

    def test_step1_array_parameters_handling(
        self,
        mock_workflow_file,
        temp_project_folder,
        mock_ai_provider,
        mock_logger
    ):
        """Test that array parameters (clarifiers) are handled correctly."""
        from workflow_orchestrator import WorkflowOrchestrator
        from steps.step1 import Step1

        input_sequence = [
            '30',  # duration
            '1',   # tone_selection
            '1',   # theme_selection
            '1',   # clarifiers - brightness_level
            ''     # Press Enter to continue to Step 2
        ]

        with patch('builtins.input', side_effect=input_sequence):
            orchestrator = WorkflowOrchestrator(
                workflow_file=mock_workflow_file,
                project_folder=temp_project_folder,
                ai_provider=mock_ai_provider,
                logger=mock_logger,
                ask_for_refinement=False
            )

            step_config = orchestrator.workflow['steps'][0]
            step1 = Step1(
                step_id='step1',
                step_config=step_config,
                workflow=orchestrator.workflow,
                user_inputs=orchestrator.user_inputs,
                step_outputs_cache=orchestrator.step_outputs_cache,
                ws_folder=orchestrator.ws_folder,
                project_folder=orchestrator.project_folder,
                ai_provider=mock_ai_provider,
                logger=mock_logger
            )

            # Execute - should NOT raise "'list' object has no attribute 'get'" error
            success = step1.execute()
            assert success == True

            # Verify clarifiers is a list
            assert isinstance(orchestrator.user_inputs['clarifiers'], list)
            assert len(orchestrator.user_inputs['clarifiers']) == 1
            assert orchestrator.user_inputs['clarifiers'][0] == 'Bright Morning'

    def test_step1_output_contract_validation(
        self,
        mock_workflow_file,
        temp_project_folder,
        mock_ai_provider,
        mock_logger
    ):
        """Test that Step1 output satisfies the contract."""
        from workflow_orchestrator import WorkflowOrchestrator
        from steps.step1 import Step1

        input_sequence = [
            '30',  # duration
            '1',   # tone_selection
            '1',   # theme_selection
            '1',   # clarifiers
            ''     # Press Enter to continue to Step 2
        ]

        with patch('builtins.input', side_effect=input_sequence):
            orchestrator = WorkflowOrchestrator(
                workflow_file=mock_workflow_file,
                project_folder=temp_project_folder,
                ai_provider=mock_ai_provider,
                logger=mock_logger,
                ask_for_refinement=False
            )

            step_config = orchestrator.workflow['steps'][0]
            step1 = Step1(
                step_id='step1',
                step_config=step_config,
                workflow=orchestrator.workflow,
                user_inputs=orchestrator.user_inputs,
                step_outputs_cache=orchestrator.step_outputs_cache,
                ws_folder=orchestrator.ws_folder,
                project_folder=orchestrator.project_folder,
                ai_provider=mock_ai_provider,
                logger=mock_logger
            )

            # Execute step1
            step1.execute()

            # Construct output - should NOT raise "Missing required field: user_inputs"
            output = step1.construct_step_output()

            # Verify all required fields are present
            assert 'final_output' in output
            assert 'user_inputs' in output['final_output']
            assert 'tone_selection' in output['final_output']['user_inputs']
            assert 'theme_selection' in output['final_output']['user_inputs']
            assert 'clarifiers' in output['final_output']['user_inputs']

    def test_workflow_state_persistence(
        self,
        mock_workflow_file,
        temp_project_folder,
        mock_ai_provider,
        mock_logger
    ):
        """Test that workflow state (duration) is saved and loaded."""
        from workflow_orchestrator import WorkflowOrchestrator

        # First run - create state
        with patch('builtins.input', return_value='30'):
            orchestrator1 = WorkflowOrchestrator(
                workflow_file=mock_workflow_file,
                project_folder=temp_project_folder,
                ai_provider=mock_ai_provider,
                logger=mock_logger,
                ask_for_refinement=False
            )

        # Verify state file was created
        state_file = os.path.join(orchestrator1.ws_folder, 'workflow_state.json')
        assert os.path.exists(state_file)

        # Second run - should load existing state (no input needed)
        with patch('builtins.input') as mock_input:
            orchestrator2 = WorkflowOrchestrator(
                workflow_file=mock_workflow_file,
                project_folder=temp_project_folder,
                ai_provider=mock_ai_provider,
                logger=mock_logger,
                ask_for_refinement=False
            )

            # Input should NOT have been called (state was loaded)
            mock_input.assert_not_called()

            # Duration should be loaded from state
            assert 'duration' in orchestrator2.user_inputs
            assert orchestrator2.user_inputs['duration']['value'] == 30


class TestWorkflowPrompts:
    """Test workflow prompts and user interactions."""

    def test_workflow_asks_ready_to_proceed_before_new_steps(self):
        """Test that workflow asks 'Ready to proceed' before executing new steps."""
        from workflow_orchestrator import WorkflowOrchestrator
        from unittest.mock import patch, Mock
        import tempfile
        import os

        temp_dir = tempfile.mkdtemp()
        workflow_file = os.path.join(temp_dir, 'test_workflow.json')

        # Create minimal workflow with step1
        workflow = {
            'durations': [30],
            'steps': [
                {
                    'step_id': 'step1',
                    'execution': [],
                    'output_contract': {
                        'final_output': {
                            'type': 'object',
                            'properties': {},
                            'required': []
                        }
                    },
                    'output_mapping': {}
                }
            ]
        }

        import json
        with open(workflow_file, 'w') as f:
            json.dump(workflow, f)

        try:
            # Mock Step1.execute() to avoid needing all its user inputs
            with patch('steps.Step1.execute', return_value=True):
                # Mock inputs: duration selection, ready to proceed (Enter)
                with patch('builtins.input', side_effect=['30', '']):
                    orchestrator = WorkflowOrchestrator(
                        workflow_file=workflow_file,
                        project_folder=temp_dir,
                        ai_provider=Mock(),
                        logger=Mock(),
                        ask_for_refinement=False
                    )

                    # Run workflow - should ask "Ready to proceed to step1?"
                    success = orchestrator.run()

                    # Verify workflow completed successfully
                    assert success == True

        finally:
            import shutil
            shutil.rmtree(temp_dir, ignore_errors=True)

    def test_workflow_skips_ready_prompt_when_resuming(self):
        """Test that 'Ready to proceed' is skipped when resuming from existing output."""
        from workflow_orchestrator import WorkflowOrchestrator
        from unittest.mock import patch, Mock
        import tempfile
        import os
        import json

        temp_dir = tempfile.mkdtemp()
        ws_folder = os.path.join(temp_dir, 'ws')
        os.makedirs(ws_folder)

        workflow_file = os.path.join(temp_dir, 'test_workflow.json')

        # Create minimal workflow
        workflow = {
            'durations': [30],
            'steps': [
                {
                    'step_id': 'step1',
                    'execution': [],
                    'output_contract': {
                        'final_output': {
                            'type': 'object',
                            'properties': {},
                            'required': []
                        }
                    },
                    'output_mapping': {}
                }
            ]
        }

        with open(workflow_file, 'w') as f:
            json.dump(workflow, f)

        # Create existing step output (simulating resume)
        step_output = {
            'final_output': {
                'test': 'data'
            }
        }
        with open(os.path.join(ws_folder, 'step_step1_output.json'), 'w') as f:
            json.dump(step_output, f)

        try:
            # When resuming, should NOT ask "ready to proceed", only ask "Resume from existing output?"
            # Mock inputs: duration selection, then resume confirmation
            with patch('builtins.input', side_effect=['30', 'y']):  # 30 = duration, y = yes to resume
                orchestrator = WorkflowOrchestrator(
                    workflow_file=workflow_file,
                    project_folder=temp_dir,
                    ai_provider=Mock(),
                    logger=Mock(),
                    ask_for_refinement=False
                )

                success = orchestrator.run()

                # Verify workflow completed
                assert success == True

        finally:
            import shutil
            shutil.rmtree(temp_dir, ignore_errors=True)


class TestStep1AestheticHistory:
    """Test Step1 previous aesthetics tracking and exclusion."""

    def test_step1_tracks_previous_aesthetics_across_reruns(self):
        """Test that Step1 tracks previous aesthetics in workflow_state.json across reruns."""
        import tempfile
        import os
        import json
        from unittest.mock import Mock, patch
        from steps import Step1

        temp_dir = tempfile.mkdtemp()
        ws_folder = os.path.join(temp_dir, 'ws')
        os.makedirs(ws_folder)

        try:
            # Simulate aesthetic concept generation execution
            step_config = {
                'execution': [
                    {
                        'type': 'prompt_execution',
                        'selection_required': True,
                        'goal': 'Generate aesthetic concepts',
                        'prompt_structure': {},
                        'output_format': {},
                        'rerun_feedback_prompt': 'Any feedback?'
                    }
                ],
                'output_contract': {
                    'final_output': {
                        'type': 'object',
                        'properties': {
                            'selected_idea': {'type': 'object'},
                            'selected_concept': {'type': 'object'}
                        },
                        'required': ['selected_idea', 'selected_concept']
                    }
                },
                'output_mapping': {
                    'selected_idea': 'selected_idea',
                    'selected_concept': 'selected_concept'
                }
            }

            step = Step1(
                step_id='step1',
                step_config=step_config,
                workflow={'steps': []},
                user_inputs={'duration': {'value': 30}},
                step_outputs_cache={},
                ws_folder=ws_folder,
                project_folder=temp_dir,
                ai_provider=Mock(),
                logger=Mock()
            )

            # Mock the API to return different aesthetics on each call (full objects)
            first_concepts = [
                {
                    'aesthetic_title': 'Neon Dreams',
                    'aesthetic_description': 'Cyberpunk vibes with neon lights',
                    'aesthetic_emotional_summary': 'Energetic and futuristic',
                    'ideas': [
                        {
                            'idea_title': 'City Lights',
                            'visual_description': 'Neon cityscape',
                            'emotional_summary': 'Vibrant',
                            'camera_framing': 'Wide shot',
                            'lighting_palette': 'Neon colors',
                            'motion_emphasis': 'Fast',
                            'loopability': 'High'
                        }
                    ]
                }
            ]
            second_concepts = [
                {
                    'aesthetic_title': 'Forest Whispers',
                    'aesthetic_description': 'Nature sounds and gentle breeze',
                    'aesthetic_emotional_summary': 'Peaceful and calm',
                    'ideas': [
                        {
                            'idea_title': 'Tree Life',
                            'visual_description': 'Forest scene',
                            'emotional_summary': 'Serene',
                            'camera_framing': 'Medium shot',
                            'lighting_palette': 'Natural green',
                            'motion_emphasis': 'Slow',
                            'loopability': 'Medium'
                        }
                    ]
                }
            ]

            # Create a mock API executor with controlled responses
            from core.api_executor import APIExecutor
            mock_api_executor = Mock(spec=APIExecutor)
            mock_api_executor.execute = Mock(side_effect=[
                {'aesthetic_concepts': first_concepts},
                {'aesthetic_concepts': second_concepts}
            ])

            # Create a mock prompt engine
            mock_prompt_engine = Mock()
            mock_prompt_engine.build_prompt = Mock(return_value="test prompt")

            # First run: User selects 'r' to rerun, then makes a selection on second run
            selected_idea = {
                'aesthetic_title': 'Forest Whispers',
                'idea_title': 'Tree Life',
                'aesthetic_description': 'Nature sounds and gentle breeze',
                'aesthetic_emotional_summary': 'Peaceful and calm',
                'visual_description': 'Forest scene',
                'emotional_summary': 'Serene',
                'camera_framing': 'Medium shot',
                'lighting_palette': 'Natural green',
                'motion_emphasis': 'Slow',
                'loopability': 'Medium'
            }

            with patch.object(step, '_select_aesthetic_concept_and_idea', side_effect=[None, selected_idea]):
                with patch('builtins.input', return_value=''):  # Skip feedback
                    step._handle_aesthetic_concept_generation(
                        step_config['execution'][0],
                        mock_prompt_engine,
                        mock_api_executor
                    )

            # Verify workflow_state.json was created and contains full aesthetic objects
            state_file = os.path.join(ws_folder, 'workflow_state.json')
            assert os.path.exists(state_file), "workflow_state.json should be created"

            with open(state_file, 'r') as f:
                workflow_state = json.load(f)

            assert 'previous_aesthetics' in workflow_state, "workflow_state should contain previous_aesthetics"

            # Verify full objects are stored, not just titles
            aesthetics = workflow_state['previous_aesthetics']
            assert len(aesthetics) == 2, "Should have 2 aesthetics (from rerun + selection)"

            # Find Neon Dreams in the list
            neon_dreams = next((a for a in aesthetics if a.get('aesthetic_title') == 'Neon Dreams'), None)
            assert neon_dreams is not None, "'Neon Dreams' should be in history"
            assert neon_dreams.get('aesthetic_description') == 'Cyberpunk vibes with neon lights', "Should store full description"
            assert neon_dreams.get('aesthetic_emotional_summary') == 'Energetic and futuristic', "Should store emotional summary"
            assert 'ideas' in neon_dreams, "Should store ideas array"
            assert len(neon_dreams['ideas']) == 1, "Should have 1 idea"
            assert neon_dreams['ideas'][0]['idea_title'] == 'City Lights', "Should store idea details"

            # Verify Forest Whispers is also stored with full data
            forest = next((a for a in aesthetics if a.get('aesthetic_title') == 'Forest Whispers'), None)
            assert forest is not None, "'Forest Whispers' should be in history"
            assert forest.get('aesthetic_description') == 'Nature sounds and gentle breeze', "Should store full description"

        finally:
            import shutil
            shutil.rmtree(temp_dir, ignore_errors=True)

    def test_step1_loads_previous_aesthetics_on_startup(self):
        """Test that Step1 loads existing previous_aesthetics (full objects) from workflow_state.json."""
        import tempfile
        import os
        import json
        from steps import Step1

        temp_dir = tempfile.mkdtemp()
        ws_folder = os.path.join(temp_dir, 'ws')
        os.makedirs(ws_folder)

        try:
            # Pre-populate workflow_state.json with previous aesthetics (full objects)
            state_file = os.path.join(ws_folder, 'workflow_state.json')
            workflow_state = {
                'duration': {'value': 30},
                'previous_aesthetics': [
                    {
                        'aesthetic_title': 'Cyberpunk City',
                        'aesthetic_description': 'Futuristic urban landscape',
                        'aesthetic_emotional_summary': 'Energetic and modern',
                        'ideas': [{'idea_title': 'Neon Streets'}]
                    },
                    {
                        'aesthetic_title': 'Ocean Dreams',
                        'aesthetic_description': 'Underwater serenity',
                        'aesthetic_emotional_summary': 'Calm and peaceful',
                        'ideas': [{'idea_title': 'Coral Reef'}]
                    },
                    {
                        'aesthetic_title': 'Desert Sunset',
                        'aesthetic_description': 'Golden hour in the desert',
                        'aesthetic_emotional_summary': 'Warm and contemplative',
                        'ideas': [{'idea_title': 'Dunes at Dusk'}]
                    }
                ]
            }
            with open(state_file, 'w') as f:
                json.dump(workflow_state, f)

            step = Step1(
                step_id='step1',
                step_config={'execution': [], 'output_contract': {'final_output': {'type': 'object', 'properties': {}, 'required': []}}},
                workflow={'steps': []},
                user_inputs={},
                step_outputs_cache={},
                ws_folder=ws_folder,
                project_folder=temp_dir,
                ai_provider=Mock(),
                logger=Mock()
            )

            # Load workflow state
            loaded_state = step._load_workflow_state()

            assert loaded_state is not None, "Should load workflow state"
            assert 'previous_aesthetics' in loaded_state, "Should have previous_aesthetics"
            assert len(loaded_state['previous_aesthetics']) == 3, "Should have 3 previous aesthetics"

            # Verify full objects are loaded
            cyberpunk = next((a for a in loaded_state['previous_aesthetics'] if a['aesthetic_title'] == 'Cyberpunk City'), None)
            assert cyberpunk is not None, "Should find Cyberpunk City"
            assert cyberpunk['aesthetic_description'] == 'Futuristic urban landscape', "Should load full description"
            assert 'ideas' in cyberpunk, "Should load ideas array"

        finally:
            import shutil
            shutil.rmtree(temp_dir, ignore_errors=True)


class TestStepDataFlow:
    """Tests for data flow between workflow components."""

    def test_user_inputs_available_to_construct_output(self):
        """Test that user_inputs stored during execution are available for output construction."""
        from steps.base_step import BaseStep
        from unittest.mock import Mock

        # Create a mock step
        class TestStep(BaseStep):
            def execute(self):
                return True

        # Setup
        user_inputs = {
            'tone_selection': ['Peaceful'],
            'theme_selection': 'Mindfulness',
            'clarifiers': ['Bright Morning'],
            'user_inputs': {
                'tone_selection': ['Peaceful'],
                'theme_selection': 'Mindfulness',
                'clarifiers': ['Bright Morning']
            },
            'user_selected_tone_selection': ['Peaceful'],
            'user_selected_theme_selection': 'Mindfulness',
            'user_selected_clarifiers': ['Bright Morning']
        }

        step_config = {
            'output_mapping': {
                'user_inputs.tone_selection': 'user_selected_tone_selection',
                'user_inputs.theme_selection': 'user_selected_theme_selection',
                'user_inputs.clarifiers': 'user_selected_clarifiers'
            },
            'output_contract': {
                'final_output': {
                    'type': 'object',
                    'properties': {
                        'user_inputs': {
                            'type': 'object',
                            'properties': {
                                'tone_selection': {'type': 'array'},
                                'theme_selection': {'type': 'string'},
                                'clarifiers': {'type': 'array'}
                            },
                            'required': ['tone_selection', 'theme_selection', 'clarifiers']
                        }
                    },
                    'required': ['user_inputs']
                }
            }
        }

        temp_folder = tempfile.mkdtemp()
        step = TestStep(
            step_id='test_step',
            step_config=step_config,
            workflow={},
            user_inputs=user_inputs,
            step_outputs_cache={},
            ws_folder=temp_folder,
            project_folder=temp_folder,
            ai_provider=Mock(),
            logger=Mock()
        )

        # Construct output - should NOT raise "Missing required field"
        output = step.construct_step_output()

        # Verify structure
        assert 'final_output' in output
        assert 'user_inputs' in output['final_output']


class TestStep2Integration:
    """Integration tests for Step 2 with real workflow.json patterns."""

    @pytest.fixture
    def step1_output(self):
        """Mock Step 1 output with scene_summary structure."""
        return {
            'final_output': {
                'scene_summary': {
                    'visual_scene_plan': {
                        'environment_type': 'Mountain temple garden',
                        'camera_framing': 'Wide establishing shot',
                        'light_direction': 'Soft morning light from east',
                        'emotional_color_tone': 'Warm, peaceful amber tones',
                        'object_placement': 'Stone lanterns in foreground',
                        'visual_contrast': 'Light mist against dark temple'
                    },
                    'animation_plan': [
                        {
                            'layer': 1,
                            'element': 'Primary Light',
                            'motion': 'Gentle sun ray movement',
                            'speed': 'Very slow'
                        },
                        {
                            'layer': 2,
                            'element': 'Secondary Air',
                            'motion': 'Mist drift',
                            'speed': 'Slow'
                        },
                        {
                            'layer': 3,
                            'element': 'Foliage',
                            'motion': 'Subtle leaf sway',
                            'speed': 'Medium'
                        },
                        {
                            'layer': 4,
                            'element': 'Particle Layer',
                            'motion': 'Dust motes float',
                            'speed': 'Very slow'
                        }
                    ]
                }
            }
        }

    @pytest.fixture
    def step2_workflow_config(self):
        """Step 2 configuration matching real workflow.json structure."""
        return {
            'step_id': 'step2',
            'name': 'Image Prompt Generation',
            'execution': [
                {
                    'goal': 'Generate model-optimized prompts',
                    'type': 'prompt_execution',
                    'prompt_structure': {
                        'global_context': 'GLOBAL RULES FOR ALL MODELS',
                        'models': {
                            'SORA_2_A': {
                                'static_prompt': 'SORA 2 — Ultra-Cinematic Anime Realism',
                                'dynamic_prompt': 'Environment: {visual_scene_plan.environment_type}\nCamera: {visual_scene_plan.camera_framing}\nMotion Anchors:\n- {animation_plan[0].element}: {animation_plan[0].motion} ({animation_plan[0].speed})\n- {animation_plan[1].element}: {animation_plan[1].motion} ({animation_plan[1].speed})'
                            },
                            'MIDJOURNEY_A': {
                                'static_prompt': 'MIDJOURNEY — Cinematic Template',
                                'dynamic_prompt': 'Lighting: {visual_scene_plan.light_direction}\nColor: {visual_scene_plan.emotional_color_tone}'
                            }
                        }
                    },
                    'dynamic_input': {
                        'visual_scene_plan.environment_type': {
                            '$ref': {
                                'step': 'step1',
                                'path': 'final_output.scene_summary.visual_scene_plan.environment_type'
                            }
                        },
                        'visual_scene_plan.camera_framing': {
                            '$ref': {
                                'step': 'step1',
                                'path': 'final_output.scene_summary.visual_scene_plan.camera_framing'
                            }
                        },
                        'visual_scene_plan.light_direction': {
                            '$ref': {
                                'step': 'step1',
                                'path': 'final_output.scene_summary.visual_scene_plan.light_direction'
                            }
                        },
                        'visual_scene_plan.emotional_color_tone': {
                            '$ref': {
                                'step': 'step1',
                                'path': 'final_output.scene_summary.visual_scene_plan.emotional_color_tone'
                            }
                        },
                        'animation_plan[0].element': {
                            '$ref': {
                                'step': 'step1',
                                'path': 'final_output.scene_summary.animation_plan[0].element'
                            }
                        },
                        'animation_plan[0].motion': {
                            '$ref': {
                                'step': 'step1',
                                'path': 'final_output.scene_summary.animation_plan[0].motion'
                            }
                        },
                        'animation_plan[0].speed': {
                            '$ref': {
                                'step': 'step1',
                                'path': 'final_output.scene_summary.animation_plan[0].speed'
                            }
                        },
                        'animation_plan[1].element': {
                            '$ref': {
                                'step': 'step1',
                                'path': 'final_output.scene_summary.animation_plan[1].element'
                            }
                        },
                        'animation_plan[1].motion': {
                            '$ref': {
                                'step': 'step1',
                                'path': 'final_output.scene_summary.animation_plan[1].motion'
                            }
                        },
                        'animation_plan[1].speed': {
                            '$ref': {
                                'step': 'step1',
                                'path': 'final_output.scene_summary.animation_plan[1].speed'
                            }
                        }
                    }
                }
            ]
        }

    def test_step2_prompt_building_with_complex_placeholders(
        self,
        step1_output,
        step2_workflow_config,
        tmp_path
    ):
        """Test that Step 2 can build prompts with dotted and bracketed placeholders."""
        from core.prompt_engine import PromptEngine
        from steps.base_step import BaseStep

        # Setup step outputs cache with step1 output
        step_outputs_cache = {
            'step1': step1_output
        }
        user_inputs = {}

        # Create a minimal BaseStep instance to use its resolve_reference method
        class MockStep(BaseStep):
            def execute(self):
                return True

        mock_step = MockStep(
            step_id='step2',
            step_config={},
            workflow={'steps': []},
            user_inputs=user_inputs,
            step_outputs_cache=step_outputs_cache,
            ws_folder=str(tmp_path),
            project_folder=str(tmp_path),
            ai_provider=Mock(),
            logger=Mock()
        )

        prompt_engine = PromptEngine(
            resolve_reference_fn=mock_step.resolve_reference,
            user_inputs=user_inputs
        )

        # Get execution config
        execution = step2_workflow_config['execution'][0]

        # Build prompt - should NOT raise KeyError about missing template variables
        result = prompt_engine.build_prompt(execution, current_step_id='step2')

        # Verify the prompt contains resolved values
        assert 'Mountain temple garden' in result
        assert 'Wide establishing shot' in result
        assert 'Soft morning light from east' in result
        assert 'Warm, peaceful amber tones' in result
        assert 'Primary Light' in result
        assert 'Gentle sun ray movement' in result
        assert 'Very slow' in result
        assert 'Secondary Air' in result
        assert 'Mist drift' in result
        assert 'Slow' in result

        # Verify multi-model structure sections
        assert 'GLOBAL RULES FOR ALL MODELS' in result
        assert 'SCENE INFORMATION' in result
        assert 'SORA_2_A' in result
        assert 'MIDJOURNEY_A' in result

    def test_step2_handles_all_animation_layers(
        self,
        step1_output,
        step2_workflow_config
    ):
        """Test that all 4 animation plan layers can be referenced."""
        from core.prompt_engine import PromptEngine
        from steps.base_step import BaseStep
        import tempfile

        # Modify config to reference all 4 layers
        step2_workflow_config['execution'][0]['prompt_structure']['models']['SORA_2_A']['dynamic_prompt'] = (
            'Layer 0: {animation_plan[0].element}\n'
            'Layer 1: {animation_plan[1].element}\n'
            'Layer 2: {animation_plan[2].element}\n'
            'Layer 3: {animation_plan[3].element}'
        )
        step2_workflow_config['execution'][0]['dynamic_input'].update({
            'animation_plan[2].element': {
                '$ref': {'step': 'step1', 'path': 'final_output.scene_summary.animation_plan[2].element'}
            },
            'animation_plan[3].element': {
                '$ref': {'step': 'step1', 'path': 'final_output.scene_summary.animation_plan[3].element'}
            }
        })

        step_outputs_cache = {'step1': step1_output}
        user_inputs = {}

        # Create a minimal BaseStep instance to use its resolve_reference method
        class MockStep(BaseStep):
            def execute(self):
                return True

        temp_folder = tempfile.mkdtemp()
        mock_step = MockStep(
            step_id='step2',
            step_config={},
            workflow={'steps': []},
            user_inputs=user_inputs,
            step_outputs_cache=step_outputs_cache,
            ws_folder=temp_folder,
            project_folder=temp_folder,
            ai_provider=Mock(),
            logger=Mock()
        )

        prompt_engine = PromptEngine(mock_step.resolve_reference, user_inputs)

        execution = step2_workflow_config['execution'][0]
        result = prompt_engine.build_prompt(execution, current_step_id='step2')

        # Verify all 4 layers are present
        assert 'Layer 0: Primary Light' in result
        assert 'Layer 1: Secondary Air' in result
        assert 'Layer 2: Foliage' in result
        assert 'Layer 3: Particle Layer' in result


class TestStep3Integration:
    """Integration tests for Step 3 file input handling and image path resolution."""

    @pytest.fixture
    def temp_project_with_image(self):
        """Create a temporary project folder with a test image."""
        from PIL import Image
        import io

        temp_dir = tempfile.mkdtemp()

        # Create a valid test image (1x1 red pixel PNG)
        image_path = os.path.join(temp_dir, "test_image.png")
        img = Image.new('RGB', (1, 1), color='red')
        img.save(image_path, 'PNG')

        yield temp_dir, image_path

        # Cleanup
        shutil.rmtree(temp_dir, ignore_errors=True)

    @pytest.fixture
    def step3_workflow_config(self):
        """Step 3 configuration with file_input_parameters."""
        return {
            'step_id': 'step3',
            'execution': [
                {
                    'type': 'file_input',
                    'file_input_parameters': {
                        'image_path': {
                            'label': 'Generated Image File',
                            'description': 'Enter the filename of the generated image',
                            'required': True,
                            'file_type': 'image',
                            'default_directory': '.'
                        }
                    }
                },
                {
                    'type': 'prompt_execution',
                    'goal': 'Analyze image',
                    'prompt_structure': {
                        'static_prompt': 'Analyze the image',
                        'dynamic_prompt': 'Image: {image_path}',
                        'image_input': '{image_path}',
                        'output_format': {
                            'analysis': 'string'
                        }
                    },
                    'dynamic_input': {
                        'image_path': '{user_selected_image_path}'
                    }
                }
            ],
            'output_mapping': {
                'image_path': 'user_selected_image_path'
            },
            'output_contract': {
                'final_output': {
                    'type': 'object',
                    'properties': {
                        'image_path': {'type': 'string'}
                    },
                    'required': ['image_path']
                }
            }
        }

    def test_step3_file_input_with_filename_only(
        self,
        temp_project_with_image,
        step3_workflow_config
    ):
        """Test that Step3 finds file in project_folder when given just filename."""
        from steps.step3 import Step3

        temp_dir, image_path = temp_project_with_image
        filename = os.path.basename(image_path)

        # Mock user input with just filename
        with patch('builtins.input', return_value=filename):
            user_inputs = {}
            step_outputs_cache = {}

            step3 = Step3(
                step_id='step3',
                step_config=step3_workflow_config,
                workflow={'steps': []},
                user_inputs=user_inputs,
                step_outputs_cache=step_outputs_cache,
                ws_folder=os.path.join(temp_dir, 'ws'),
                project_folder=temp_dir,
                ai_provider=Mock(),
                logger=Mock()
            )

            # Execute file input
            execution = step3_workflow_config['execution'][0]
            step3._get_image_path(execution)

            # Verify file path was stored with user_selected_ prefix
            assert 'user_selected_image_path' in user_inputs
            assert user_inputs['user_selected_image_path'] == image_path
            assert os.path.exists(user_inputs['user_selected_image_path'])

    def test_step3_file_input_with_relative_path(
        self,
        temp_project_with_image,
        step3_workflow_config
    ):
        """Test that Step3 resolves relative paths relative to project_folder."""
        from steps.step3 import Step3

        temp_dir, _ = temp_project_with_image

        # Create subdirectory with image
        subdir = os.path.join(temp_dir, 'images')
        os.makedirs(subdir)
        image_path = os.path.join(subdir, 'test_image.png')
        with open(image_path, 'wb') as f:
            f.write(b'\x89PNG\r\n\x1a\n')

        # Mock user input with relative path
        with patch('builtins.input', return_value='images/test_image.png'):
            user_inputs = {}
            step_outputs_cache = {}

            step3 = Step3(
                step_id='step3',
                step_config=step3_workflow_config,
                workflow={'steps': []},
                user_inputs=user_inputs,
                step_outputs_cache=step_outputs_cache,
                ws_folder=os.path.join(temp_dir, 'ws'),
                project_folder=temp_dir,
                ai_provider=Mock(),
                logger=Mock()
            )

            # Execute file input
            execution = step3_workflow_config['execution'][0]
            step3._get_image_path(execution)

            # Verify correct path resolution (normalize paths for cross-platform compatibility)
            assert 'user_selected_image_path' in user_inputs
            assert os.path.normpath(user_inputs['user_selected_image_path']) == os.path.normpath(image_path)
            assert 'images' in user_inputs['user_selected_image_path']

    def test_step3_file_input_with_absolute_path(
        self,
        temp_project_with_image,
        step3_workflow_config
    ):
        """Test that Step3 handles absolute paths correctly."""
        from steps.step3 import Step3

        temp_dir, image_path = temp_project_with_image

        # Mock user input with absolute path
        with patch('builtins.input', return_value=image_path):
            user_inputs = {}
            step_outputs_cache = {}

            step3 = Step3(
                step_id='step3',
                step_config=step3_workflow_config,
                workflow={'steps': []},
                user_inputs=user_inputs,
                step_outputs_cache=step_outputs_cache,
                ws_folder=os.path.join(temp_dir, 'ws'),
                project_folder=temp_dir,
                ai_provider=Mock(),
                logger=Mock()
            )

            # Execute file input
            execution = step3_workflow_config['execution'][0]
            step3._get_image_path(execution)

            # Verify path is stored correctly
            assert 'user_selected_image_path' in user_inputs
            assert user_inputs['user_selected_image_path'] == image_path

    def test_step3_rejects_nonexistent_file(
        self,
        temp_project_with_image,
        step3_workflow_config
    ):
        """Test that Step3 rejects file paths that don't exist."""
        from steps.step3 import Step3

        temp_dir, image_path = temp_project_with_image

        # Mock user input: first nonexistent, then valid
        with patch('builtins.input', side_effect=['nonexistent.png', os.path.basename(image_path)]):
            user_inputs = {}
            step_outputs_cache = {}
            mock_logger = Mock()

            step3 = Step3(
                step_id='step3',
                step_config=step3_workflow_config,
                workflow={'steps': []},
                user_inputs=user_inputs,
                step_outputs_cache=step_outputs_cache,
                ws_folder=os.path.join(temp_dir, 'ws'),
                project_folder=temp_dir,
                ai_provider=Mock(),
                logger=mock_logger
            )

            # Execute file input
            execution = step3_workflow_config['execution'][0]
            step3._get_image_path(execution)

            # Verify error was logged for nonexistent file
            mock_logger.error.assert_called()
            error_calls = [call[0][0] for call in mock_logger.error.call_args_list]
            assert any('File not found' in str(call) for call in error_calls)

            # Verify valid file was eventually accepted
            assert 'user_selected_image_path' in user_inputs

    def test_step3_image_path_resolution_in_prompt_execution(
        self,
        temp_project_with_image,
        step3_workflow_config
    ):
        """Test that image_path is correctly resolved from user_selected_image_path in prompt execution."""
        from steps.step3 import Step3

        temp_dir, image_path = temp_project_with_image

        user_inputs = {
            'user_selected_image_path': image_path
        }
        step_outputs_cache = {}

        step3 = Step3(
            step_id='step3',
            step_config=step3_workflow_config,
            workflow={'steps': []},
            user_inputs=user_inputs,
            step_outputs_cache=step_outputs_cache,
            ws_folder=os.path.join(temp_dir, 'ws'),
            project_folder=temp_dir,
            ai_provider=Mock(),
            logger=Mock()
        )

        # Test image path resolution
        execution = step3_workflow_config['execution'][1]
        resolved_path = step3._resolve_image_path('{image_path}', execution)

        # Verify path was resolved from user_selected_image_path
        assert resolved_path == image_path

    def test_step3_regression_ws_folder_not_used_for_file_lookup(
        self,
        temp_project_with_image,
        step3_workflow_config
    ):
        """REGRESSION TEST: Ensure files are looked up in project_folder, not ws_folder."""
        from steps.step3 import Step3

        temp_dir, image_path = temp_project_with_image
        filename = os.path.basename(image_path)

        # Create ws_folder (different from project_folder)
        ws_folder = os.path.join(temp_dir, 'ws')
        os.makedirs(ws_folder, exist_ok=True)

        # Image is in project_folder, NOT in ws_folder
        assert os.path.exists(image_path)
        assert not os.path.exists(os.path.join(ws_folder, filename))

        # Mock user input with just filename
        with patch('builtins.input', return_value=filename):
            user_inputs = {}
            step_outputs_cache = {}

            step3 = Step3(
                step_id='step3',
                step_config=step3_workflow_config,
                workflow={'steps': []},
                user_inputs=user_inputs,
                step_outputs_cache=step_outputs_cache,
                ws_folder=ws_folder,
                project_folder=temp_dir,
                ai_provider=Mock(),
                logger=Mock()
            )

            # Execute file input - should find file in project_folder
            execution = step3_workflow_config['execution'][0]
            step3._get_image_path(execution)

            # Verify file was found in project_folder (not ws_folder)
            assert 'user_selected_image_path' in user_inputs
            assert user_inputs['user_selected_image_path'] == image_path
            assert temp_dir in user_inputs['user_selected_image_path']
            assert ws_folder not in user_inputs['user_selected_image_path']


class TestStep4Integration:
    """Integration tests for Step 4 text generation with paragraph selection and rerun."""

    @pytest.fixture
    def step4_workflow_config(self):
        """Step 4 configuration with text_sets generation."""
        return {
            'step_id': 'step4',
            'execution': [
                {
                    'type': 'prompt_execution',
                    'goal': 'Generate text sets with addressed/non-addressed paragraphs',
                    'prompt_structure': {
                        'static_prompt': 'Generate creative text based on the project theme',
                        'dynamic_prompt': 'Theme: {theme_selection}\nTone: {tone_selection}\nDuration: {duration}',
                        'output_format': {
                            'text_sets': [
                                {
                                    'paragraphs': [
                                        {'addressed': 'string'},
                                        {'non_addressed': 'string'}
                                    ]
                                }
                            ] * 3  # 3 text sets
                        }
                    },
                    'dynamic_input': {
                        'theme_selection': '{user_selected_theme_selection}',
                        'tone_selection': '{user_selected_tone_selection}',
                        'duration': '{duration}'
                    }
                }
            ],
            'output_mapping': {
                'text_sets': 'api_response.text_sets',
                'selected_paragraph': 'selected_paragraph'
            },
            'output_contract': {
                'final_output': {
                    'type': 'object',
                    'properties': {},
                    'required': []
                }
            }
        }

    def test_step4_text_generation_and_selection(
        self,
        step4_workflow_config
    ):
        """Test Step4 generates text sets and handles paragraph selection."""
        from steps.step4 import Step4
        import tempfile

        temp_dir = tempfile.mkdtemp()
        ws_folder = os.path.join(temp_dir, 'ws')
        os.makedirs(ws_folder)

        # Mock AI response
        mock_response = {
            'text_sets': [
                {
                    'set_id': 'set_1',
                    'paragraphs': [
                        {'paragraph_id': 1, 'type': 'addressed', 'sentences': ['Hey there!', 'Welcome to our peaceful space.']},
                        {'paragraph_id': 2, 'type': 'non_addressed', 'sentences': ['A serene environment awaits.']}
                    ]
                },
                {
                    'set_id': 'set_2',
                    'paragraphs': [
                        {'paragraph_id': 1, 'type': 'addressed', 'sentences': ['Hello friend!', 'Find your calm here.']},
                        {'paragraph_id': 2, 'type': 'non_addressed', 'sentences': ['Tranquility fills the air.']}
                    ]
                },
                {
                    'set_id': 'set_3',
                    'paragraphs': [
                        {'paragraph_id': 1, 'type': 'addressed', 'sentences': ['Greetings!', 'Your journey to peace starts now.']},
                        {'paragraph_id': 2, 'type': 'non_addressed', 'sentences': ['Stillness surrounds you.']}
                    ]
                }
            ]
        }

        user_inputs = {
            'user_selected_theme_selection': 'Mindfulness',
            'user_selected_tone_selection': 'Peaceful',
            'duration': {'value': 30}
        }

        mock_ai = Mock()
        mock_ai.call_api.return_value = json.dumps(mock_response)

        # Mock user selecting first paragraph (they're numbered sequentially)
        with patch('builtins.input', return_value='1'):  # Select paragraph 1
            step4 = Step4(
                step_id='step4',
                step_config=step4_workflow_config,
                workflow={'steps': []},
                user_inputs=user_inputs,
                step_outputs_cache={},
                ws_folder=ws_folder,
                project_folder=temp_dir,
                ai_provider=mock_ai,
                logger=Mock()
            )

            success = step4.execute()

            # Verify execution succeeded
            assert success == True

            # Verify text_sets were stored in api_response
            assert 'api_response' in user_inputs
            assert 'text_sets' in user_inputs['api_response']
            assert len(user_inputs['api_response']['text_sets']) == 3

            # Verify paragraph was selected
            assert 'selected_paragraph' in user_inputs
            # The selected paragraph should have type and sentences
            paragraph = user_inputs['selected_paragraph']
            assert 'paragraph_id' in paragraph
            assert paragraph['paragraph_id'] == 1
            assert 'sentences' in paragraph

        # Cleanup
        shutil.rmtree(temp_dir, ignore_errors=True)

    def test_step4_handles_rerun_with_feedback(
        self,
        step4_workflow_config
    ):
        """Test Step4 can regenerate paragraphs with user feedback."""
        from steps.step4 import Step4
        import tempfile

        temp_dir = tempfile.mkdtemp()
        ws_folder = os.path.join(temp_dir, 'ws')
        os.makedirs(ws_folder)

        # Initial response
        initial_response = {
            'text_sets': [
                {
                    'set_id': 'set_1',
                    'paragraphs': [
                        {'paragraph_id': 1, 'type': 'addressed', 'sentences': ['Initial addressed text']},
                        {'paragraph_id': 2, 'type': 'non_addressed', 'sentences': ['Initial non-addressed text']}
                    ]
                }
            ]
        }

        # Regenerated response after feedback
        regenerated_response = {
            'text_sets': [
                {
                    'set_id': 'set_1',
                    'paragraphs': [
                        {'paragraph_id': 1, 'type': 'addressed', 'sentences': ['Improved addressed text with more detail']},
                        {'paragraph_id': 2, 'type': 'non_addressed', 'sentences': ['Enhanced non-addressed text']}
                    ]
                }
            ]
        }

        user_inputs = {
            'user_selected_theme_selection': 'Focus',
            'user_selected_tone_selection': 'Energetic',
            'duration': {'value': 15}
        }

        mock_ai = Mock()
        mock_ai.call_api.side_effect = [
            json.dumps(initial_response),
            json.dumps(regenerated_response)
        ]

        # Mock user: rerun (r), provide feedback (one line + empty line), then select paragraph (1)
        with patch('builtins.input', side_effect=['r', 'Make it more detailed', '', '1']):
            step4 = Step4(
                step_id='step4',
                step_config=step4_workflow_config,
                workflow={'steps': []},
                user_inputs=user_inputs,
                step_outputs_cache={},
                ws_folder=ws_folder,
                project_folder=temp_dir,
                ai_provider=mock_ai,
                logger=Mock()
            )

            success = step4.execute()

            # Verify AI was called twice (initial + regeneration)
            assert mock_ai.call_api.call_count == 2

            # Verify text_sets were regenerated (stored in api_response)
            assert 'api_response' in user_inputs
            assert 'text_sets' in user_inputs['api_response']
            # The final text_sets should be the regenerated ones
            assert user_inputs['api_response']['text_sets'][0]['paragraphs'][0]['sentences'][0] == 'Improved addressed text with more detail'

            # Verify paragraph selection happened
            assert 'selected_paragraph' in user_inputs

        shutil.rmtree(temp_dir, ignore_errors=True)


class TestStep5Integration:
    """Integration tests for Step 5 voice generation."""

    @pytest.fixture
    def step5_workflow_config(self):
        """Step 5 configuration."""
        return {
            'step_id': 'step5',
            'execution': [
                {
                    'type': 'prompt_execution',
                    'goal': 'Generate voice direction options',
                    'prompt_structure': {
                        'static_prompt': 'Generate voice directions',
                        'output_format': {
                            'voice_directions': [
                                {'label': 'string', 'description': 'string', 'elevenlabs_prompt': 'string'}
                            ] * 5
                        }
                    }
                }
            ],
            'output_mapping': {
                'voice_directions': 'api_response.voice_directions',
                'selected_voice': 'user_selected_voice'
            },
            'output_contract': {
                'final_output': {
                    'type': 'object',
                    'properties': {},
                    'required': []
                }
            }
        }

    def test_step5_voice_generation_and_selection(
        self,
        step5_workflow_config
    ):
        """Test Step5 generates voice options and handles selection."""
        from steps.step5 import Step5
        import tempfile

        temp_dir = tempfile.mkdtemp()
        ws_folder = os.path.join(temp_dir, 'ws')
        os.makedirs(ws_folder)

        mock_response = {
            'voice_directions': [
                {
                    'label': 'Calm Narrator',
                    'description': 'Soothing, gentle voice',
                    'elevenlabs_prompt': 'soft, calm, gentle, soothing narrator'
                },
                {
                    'label': 'Energetic Guide',
                    'description': 'Upbeat, motivating voice',
                    'elevenlabs_prompt': 'energetic, upbeat, motivating guide'
                }
            ]
        }

        user_inputs = {}
        mock_ai = Mock()
        mock_ai.call_api.return_value = json.dumps(mock_response)

        # Mock user selecting option 1
        with patch('builtins.input', return_value='1'):
            step5 = Step5(
                step_id='step5',
                step_config=step5_workflow_config,
                workflow={'steps': []},
                user_inputs=user_inputs,
                step_outputs_cache={},
                ws_folder=ws_folder,
                project_folder=temp_dir,
                ai_provider=mock_ai,
                logger=Mock()
            )

            success = step5.execute()

            assert success == True
            # Step5 stores selection in 'selected_voice_directions' dict
            assert 'selected_voice_directions' in user_inputs
            # The dict has keys like 'voice_1'
            assert len(user_inputs['selected_voice_directions']) > 0
            first_voice = list(user_inputs['selected_voice_directions'].values())[0]
            assert first_voice['label'] == 'Calm Narrator'

        shutil.rmtree(temp_dir, ignore_errors=True)


class TestStep6Integration:
    """Integration tests for Step 6 music generation with dual refinement."""

    @pytest.fixture
    def step6_workflow_config(self):
        """Step 6 configuration with music directions and dual refinement."""
        return {
            'step_id': 'step6',
            'execution': [
                {
                    'type': 'prompt_execution',
                    'goal': 'Generate music direction options',
                    'prompt_structure': {
                        'static_prompt': 'Generate music directions',
                        'output_format': {
                            'dynamic_options': [
                                {'name': 'string', 'description': 'string'}
                            ] * 5
                        }
                    }
                },
                {
                    'type': 'prompt_execution',
                    'goal': 'Generate ElevenLabs music prompts',
                    'prompt_structure': {
                        'static_prompt': 'Generate music prompts',
                        'dynamic_prompt': 'Selected direction: {selected_music_direction}',
                        'output_format': {
                            'track_title': 'string',
                            'elevenlabs_prompt_technical': 'string',
                            'elevenlabs_prompt_theatrical': 'string'
                        }
                    },
                    'dynamic_input': {
                        'selected_music_direction': '{user_selected_music_direction}'
                    }
                }
            ],
            'output_mapping': {
                'dynamic_options': 'api_response.dynamic_options',
                'track_title': 'execution[1].track_title',
                'elevenlabs_prompt_technical': 'execution[1].elevenlabs_prompt_technical',
                'elevenlabs_prompt_theatrical': 'execution[1].elevenlabs_prompt_theatrical'
            },
            'output_contract': {
                'final_output': {
                    'type': 'object',
                    'properties': {},
                    'required': []
                }
            }
        }

    def test_step6_music_generation_and_selection(
        self,
        step6_workflow_config
    ):
        """Test Step6 generates music options and handles selection."""
        from steps.step6 import Step6
        import tempfile

        temp_dir = tempfile.mkdtemp()
        ws_folder = os.path.join(temp_dir, 'ws')
        os.makedirs(ws_folder)

        # Mock responses
        music_directions_response = {
            'dynamic_options': [
                {'name': 'Ambient Calm', 'description': 'Soft, atmospheric sounds'},
                {'name': 'Upbeat Energy', 'description': 'Energetic, motivating beats'}
            ]
        }

        music_prompts_response = {
            'track_title': 'Ambient Calm',
            'elevenlabs_prompt_technical': 'ambient, calm, peaceful, atmospheric',
            'elevenlabs_prompt_theatrical': 'soft, gentle, tranquil soundscape'
        }

        user_inputs = {}
        mock_ai = Mock()
        mock_ai.call_api.side_effect = [
            json.dumps(music_directions_response),
            json.dumps(music_prompts_response)
        ]

        # Mock user selecting option 1, then no refinement
        with patch('builtins.input', side_effect=['1', '']):
            step6 = Step6(
                step_id='step6',
                step_config=step6_workflow_config,
                workflow={'steps': []},
                user_inputs=user_inputs,
                step_outputs_cache={},
                ws_folder=ws_folder,
                project_folder=temp_dir,
                ai_provider=mock_ai,
                logger=Mock(),
                ask_for_refinement=False
            )

            success = step6.execute()

            # Verify execution succeeded
            assert success == True

            # Verify music directions were generated
            assert 'api_response' in user_inputs

            # Verify AI was called twice (directions + prompts)
            assert mock_ai.call_api.call_count == 2

        shutil.rmtree(temp_dir, ignore_errors=True)

    def test_step6_handles_reselection(
        self,
        step6_workflow_config
    ):
        """Test Step6 allows user to reselect different music option."""
        from steps.step6 import Step6
        import tempfile

        temp_dir = tempfile.mkdtemp()
        ws_folder = os.path.join(temp_dir, 'ws')
        os.makedirs(ws_folder)

        music_directions_response = {
            'dynamic_options': [
                {'name': 'Option 1', 'description': 'First option'},
                {'name': 'Option 2', 'description': 'Second option'}
            ]
        }

        music_prompts_response_1 = {
            'track_title': 'Serene Journey',
            'elevenlabs_prompt_technical': 'First technical music prompt',
            'elevenlabs_prompt_theatrical': 'First theatrical music prompt'
        }

        music_prompts_response_2 = {
            'track_title': 'Dynamic Adventure',
            'elevenlabs_prompt_technical': 'Second technical music prompt after reselection',
            'elevenlabs_prompt_theatrical': 'Second theatrical music prompt after reselection'
        }

        user_inputs = {}
        mock_ai = Mock()
        mock_ai.call_api.side_effect = [
            json.dumps(music_directions_response),
            json.dumps(music_prompts_response_1),
            json.dumps(music_prompts_response_2)
        ]

        # Mock user: select 1, refine method 1 (reselect), select 2, done with refinement
        with patch('builtins.input', side_effect=['1', '1', '2', '', '']):
            step6 = Step6(
                step_id='step6',
                step_config=step6_workflow_config,
                workflow={'steps': []},
                user_inputs=user_inputs,
                step_outputs_cache={},
                ws_folder=ws_folder,
                project_folder=temp_dir,
                ai_provider=mock_ai,
                logger=Mock(),
                ask_for_refinement=True
            )

            success = step6.execute()

            # Verify AI was called 3 times (directions + 2 prompt generations)
            assert mock_ai.call_api.call_count == 3

        shutil.rmtree(temp_dir, ignore_errors=True)

    def test_step6_handles_refinement_with_feedback(
        self,
        step6_workflow_config
    ):
        """Test Step6 allows refinement of prompts with user feedback."""
        from steps.step6 import Step6
        import tempfile

        temp_dir = tempfile.mkdtemp()
        ws_folder = os.path.join(temp_dir, 'ws')
        os.makedirs(ws_folder)

        music_directions_response = {
            'dynamic_options': [
                {'name': 'Calm', 'description': 'Peaceful music'}
            ]
        }

        initial_prompts = {
            'track_title': 'Calm Atmosphere',
            'elevenlabs_prompt_technical': 'Initial technical music prompt',
            'elevenlabs_prompt_theatrical': 'Initial theatrical music prompt'
        }

        refined_prompts = {
            'track_title': 'Calm Atmosphere',
            'elevenlabs_prompt_technical': 'Refined technical music prompt with more atmospheric details',
            'elevenlabs_prompt_theatrical': 'Refined theatrical music prompt with more atmospheric details'
        }

        user_inputs = {}
        mock_ai = Mock()
        mock_ai.call_api.side_effect = [
            json.dumps(music_directions_response),
            json.dumps(initial_prompts),
            json.dumps(refined_prompts)
        ]

        # Mock user: select 1, refine method 2, provide feedback, done
        with patch('builtins.input', side_effect=['1', '2', 'Make it more atmospheric', '', '']):
            step6 = Step6(
                step_id='step6',
                step_config=step6_workflow_config,
                workflow={'steps': []},
                user_inputs=user_inputs,
                step_outputs_cache={},
                ws_folder=ws_folder,
                project_folder=temp_dir,
                ai_provider=mock_ai,
                logger=Mock(),
                ask_for_refinement=True
            )

            success = step6.execute()

            # Verify AI was called 3 times (directions + initial + refined)
            assert mock_ai.call_api.call_count == 3

        shutil.rmtree(temp_dir, ignore_errors=True)


class TestStep7Integration:
    """Integration tests for Step 7 text overlay color generation with image analysis."""

    @pytest.fixture
    def step7_workflow_config(self):
        """Step 7 configuration with image analysis and color generation."""
        return {
            'step_id': 'step7',
            'execution': [
                {
                    'type': 'prompt_execution',
                    'goal': 'Generate color combinations for text overlay',
                    'prompt_structure': {
                        'static_prompt': 'Analyze image and generate color combinations',
                        'dynamic_prompt': 'Placement: {placement}',
                        'image_input': '{image_path}',
                        'output_format': {
                            'themes': [
                                {
                                    'theme_name': 'string',
                                    'options': [
                                        {
                                            'font_name': 'string',
                                            'text_color': 'string',
                                            'stroke_color': 'string',
                                            'shadow_color': 'string',
                                            'shadow_opacity': 'integer',
                                            'shadow_angle': 'integer',
                                            'shadow_distance': 'integer',
                                            'shadow_size': 'integer',
                                            'shadow_blur': 'integer'
                                        }
                                    ] * 5
                                }
                            ] * 3
                        }
                    },
                    'dynamic_input': {
                        'placement': '{user_selected_placement}',
                        'image_path': '{user_selected_image_path}'
                    }
                }
            ],
            'output_mapping': {
                'themes': 'api_response.themes',
                'selected_colors': 'user_selected_colors'
            },
            'output_contract': {
                'final_output': {
                    'type': 'object',
                    'properties': {},
                    'required': []
                }
            }
        }

    @pytest.fixture
    def temp_project_with_image(self):
        """Create a temporary project folder with a test image."""
        from PIL import Image

        temp_dir = tempfile.mkdtemp()

        # Create ws folder
        ws_folder = os.path.join(temp_dir, 'ws')
        os.makedirs(ws_folder)

        # Create a valid test image (1x1 red pixel PNG)
        image_path = os.path.join(temp_dir, "test_image.png")
        img = Image.new('RGB', (1, 1), color='red')
        img.save(image_path, 'PNG')

        yield temp_dir, ws_folder, image_path

        # Cleanup
        shutil.rmtree(temp_dir, ignore_errors=True)

    def test_step7_color_generation_with_image_analysis(
        self,
        step7_workflow_config,
        temp_project_with_image
    ):
        """Test Step7 analyzes image and generates color combinations."""
        from steps.step7 import Step7

        temp_dir, ws_folder, image_path = temp_project_with_image

        # Mock color themes response
        color_response = {
            'themes': [
                {
                    'theme_name': 'Warm & Inviting',
                    'options': [
                        {
                            'font_name': 'Arial',
                            'text_color': '#F7F6ED',
                            'stroke_color': '#1E2633',
                            'shadow_color': '#000000',
                            'shadow_opacity': 50,
                            'shadow_angle': 135,
                            'shadow_distance': 3,
                            'shadow_size': 1,
                            'shadow_blur': 6
                        }
                    ] * 5
                },
                {
                    'theme_name': 'Cool & Modern',
                    'options': [
                        {
                            'font_name': 'Helvetica',
                            'text_color': '#FFFFFF',
                            'stroke_color': '#2A3F5F',
                            'shadow_color': '#000000',
                            'shadow_opacity': 45,
                            'shadow_angle': 135,
                            'shadow_distance': 3,
                            'shadow_size': 1,
                            'shadow_blur': 6
                        }
                    ] * 5
                },
                {
                    'theme_name': 'Bold & Dramatic',
                    'options': [
                        {
                            'font_name': 'Impact',
                            'text_color': '#FFD700',
                            'stroke_color': '#000000',
                            'shadow_color': '#333333',
                            'shadow_opacity': 60,
                            'shadow_angle': 135,
                            'shadow_distance': 4,
                            'shadow_size': 2,
                            'shadow_blur': 8
                        }
                    ] * 5
                }
            ]
        }

        user_inputs = {
            'user_selected_image_path': image_path
        }

        mock_ai = Mock()
        mock_ai.call_api.return_value = json.dumps(color_response)

        # Mock user: select placement (top), select theme 1, select option 1
        with patch('builtins.input', side_effect=['1', '1', '1']):
            step7 = Step7(
                step_id='step7',
                step_config=step7_workflow_config,
                workflow={'steps': []},
                user_inputs=user_inputs,
                step_outputs_cache={},
                ws_folder=ws_folder,
                project_folder=temp_dir,
                ai_provider=mock_ai,
                logger=Mock()
            )

            success = step7.execute()

            # Verify execution succeeded
            assert success == True

            # Verify themes were generated
            assert 'api_response' in user_inputs
            assert 'themes' in user_inputs['api_response']
            assert len(user_inputs['api_response']['themes']) == 3

            # Verify color selection was made
            assert 'selected_option' in user_inputs
            assert 'selected_combo_number' in user_inputs
            assert 'selected_theme_name' in user_inputs

            # Verify image was used in API call (check that call_api was called with image)
            assert mock_ai.call_api.called

    def test_step7_handles_different_placements(
        self,
        step7_workflow_config,
        temp_project_with_image
    ):
        """Test Step7 handles different text placement options (top/middle/bottom)."""
        from steps.step7 import Step7

        temp_dir, ws_folder, image_path = temp_project_with_image

        color_response = {
            'themes': [
                {
                    'theme_name': 'Test Theme',
                    'options': [
                        {
                            'font_name': 'Arial',
                            'text_color': '#FFFFFF',
                            'stroke_color': '#000000',
                            'shadow_color': '#333333',
                            'shadow_opacity': 50,
                            'shadow_angle': 135,
                            'shadow_distance': 3,
                            'shadow_size': 1,
                            'shadow_blur': 6
                        }
                    ]
                }
            ]
        }

        user_inputs = {
            'user_selected_image_path': image_path
        }

        mock_ai = Mock()
        mock_ai.call_api.return_value = json.dumps(color_response)

        # Test with placement = middle (option 2)
        with patch('builtins.input', side_effect=['2', '1', '1']):
            step7 = Step7(
                step_id='step7',
                step_config=step7_workflow_config,
                workflow={'steps': []},
                user_inputs=user_inputs,
                step_outputs_cache={},
                ws_folder=ws_folder,
                project_folder=temp_dir,
                ai_provider=mock_ai,
                logger=Mock()
            )

            success = step7.execute()

            # Verify placement was stored
            assert 'placement' in user_inputs
            # Placement should be 'middle' or similar
            assert user_inputs['placement'] in ['top', 'middle', 'bottom']

    def test_step7_regression_uses_project_folder_for_image(
        self,
        step7_workflow_config,
        temp_project_with_image
    ):
        """REGRESSION TEST: Verify Step7 finds image in project_folder, not ws_folder."""
        from steps.step7 import Step7

        temp_dir, ws_folder, image_path = temp_project_with_image

        # Image is in project_folder, NOT in ws_folder
        assert os.path.exists(image_path)
        assert temp_dir in image_path
        assert ws_folder not in image_path

        color_response = {
            'themes': [
                {
                    'theme_name': 'Test',
                    'options': [{'font_name': 'Arial', 'text_color': '#FFF', 'stroke_color': '#000', 'shadow_color': '#333',
                                 'shadow_opacity': 50, 'shadow_angle': 135, 'shadow_distance': 3,
                                 'shadow_size': 1, 'shadow_blur': 6}]
                }
            ]
        }

        # Store image path with just filename (should resolve to project_folder)
        user_inputs = {
            'user_selected_image_path': image_path
        }

        mock_ai = Mock()
        mock_ai.call_api.return_value = json.dumps(color_response)

        with patch('builtins.input', side_effect=['1', '1', '1']):
            step7 = Step7(
                step_id='step7',
                step_config=step7_workflow_config,
                workflow={'steps': []},
                user_inputs=user_inputs,
                step_outputs_cache={},
                ws_folder=ws_folder,
                project_folder=temp_dir,
                ai_provider=mock_ai,
                logger=Mock()
            )

            # Should succeed without FileNotFoundError
            success = step7.execute()
            assert success == True


class TestStep8Integration:
    """Integration tests for Step 8 workflow summary export."""

    @pytest.fixture
    def step8_workflow_config(self):
        """Step 8 configuration."""
        return {
            'step_id': 'step8',
            'execution': [
                {
                    'export_parameters': {
                        'filename': 'test_summary.txt',
                        'save_location': 'project_folder'
                    }
                }
            ],
            'output_mapping': {
                'summary_file': 'summary_file',
                'exported': 'exported'
            },
            'output_contract': {
                'final_output': {
                    'type': 'object',
                    'properties': {
                        'summary_file': {'type': 'string'},
                        'exported': {'type': 'boolean'}
                    },
                    'required': ['summary_file', 'exported']
                }
            }
        }

    def test_step8_exports_summary_file(
        self,
        step8_workflow_config
    ):
        """Test Step8 creates summary file with workflow data."""
        from steps.step8 import Step8
        import tempfile

        temp_dir = tempfile.mkdtemp()
        ws_folder = os.path.join(temp_dir, 'ws')
        os.makedirs(ws_folder)

        # Create some step outputs
        step_outputs_cache = {
            'step1': {
                'final_output': {
                    'user_inputs': {
                        'project_name': 'Test Project',
                        'duration': {'value': 30}
                    }
                }
            },
            'step2': {
                'final_output': {
                    'prompts': {
                        'SORA_2_A': 'Test image prompt'
                    }
                }
            }
        }

        user_inputs = {}

        step8 = Step8(
            step_id='step8',
            step_config=step8_workflow_config,
            workflow={'steps': []},
            user_inputs=user_inputs,
            step_outputs_cache=step_outputs_cache,
            ws_folder=ws_folder,
            project_folder=temp_dir,
            ai_provider=Mock(),
            logger=Mock()
        )

        success = step8.execute()

        # Verify execution succeeded
        assert success == True

        # Verify file was created
        expected_path = os.path.join(temp_dir, 'test_summary.txt')
        assert os.path.exists(expected_path)

        # Verify file contains summary data
        with open(expected_path, 'r', encoding='utf-8') as f:
            content = f.read()
            assert 'WORKFLOW SUMMARY' in content
            assert 'STEP 1: CREATIVE DIRECTION' in content
            # File should have some content
            assert len(content) > 100

        # Verify results stored
        assert user_inputs['summary_file'] == expected_path
        assert user_inputs['exported'] == True

        shutil.rmtree(temp_dir, ignore_errors=True)

    def test_step8_handles_missing_step_outputs(
        self,
        step8_workflow_config
    ):
        """Test Step8 gracefully handles missing step outputs."""
        from steps.step8 import Step8
        import tempfile

        temp_dir = tempfile.mkdtemp()
        ws_folder = os.path.join(temp_dir, 'ws')
        os.makedirs(ws_folder)

        # Empty step outputs
        step_outputs_cache = {}
        user_inputs = {}

        step8 = Step8(
            step_id='step8',
            step_config=step8_workflow_config,
            workflow={'steps': []},
            user_inputs=user_inputs,
            step_outputs_cache=step_outputs_cache,
            ws_folder=ws_folder,
            project_folder=temp_dir,
            ai_provider=Mock(),
            logger=Mock()
        )

        success = step8.execute()

        # Should still succeed (just with minimal content)
        assert success == True

        # Verify file was created
        expected_path = os.path.join(temp_dir, 'test_summary.txt')
        assert os.path.exists(expected_path)

        shutil.rmtree(temp_dir, ignore_errors=True)


if __name__ == '__main__':
    pytest.main([__file__, '-v'])
