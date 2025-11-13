# Workflow Processor Refactoring Design

## Overview
Refactor the monolithic `workflow_processor.py` into a modular, class-based architecture where each step is self-contained.

## Goals
1. **Maintainability**: Each step is isolated in its own class
2. **Testability**: Steps can be tested independently
3. **Traceability**: All code includes line number comments from original source
4. **Compatibility**: Can apply bug fixes to both old and new codebase

## Architecture

### Directory Structure
```
refactor/
├── steps/
│   ├── __init__.py
│   ├── base_step.py           # Base class for all steps
│   ├── step1.py               # User selection step
│   ├── step2.py               # Image prompt generation
│   ├── step3.py               # Video prompt generation
│   ├── step4.py               # Text generation
│   ├── step5.py               # Voice generation
│   ├── step6.py               # Music generation
│   ├── step7.py               # TBD
│   └── step8.py               # TBD
├── core/                       # **NEW: Reusable core modules**
│   ├── __init__.py
│   ├── prompt_engine.py        # Unified prompt construction
│   ├── api_executor.py         # Unified API execution
│   ├── selection_helper.py     # Reusable selection UI
│   ├── display_formatter.py    # Unified output formatting
│   └── refinement_mixin.py     # Reusable refinement workflow
├── api/
│   ├── __init__.py
│   ├── base_provider.py       # Abstract API provider
│   ├── openai_provider.py     # OpenAI implementation
│   └── claude_provider.py     # Claude implementation
├── utils/
│   ├── __init__.py
│   ├── logging_utils.py       # Logging configuration
│   ├── json_utils.py          # JSON parsing helpers
│   └── input_utils.py         # User input helpers
├── workflow_orchestrator.py   # Main orchestrator
└── main.py                    # Entry point

## Class Hierarchy

### BaseStep
All steps inherit from this base class which provides:
- Reference to workflow definition
- Reference to shared user_inputs state
- Reference to AI provider
- Common methods: save/load step output, resolve references, validate output
- Refinement capabilities (for steps 2, 3, 6)

### Individual Step Classes
Each step class:
- Inherits from BaseStep
- Implements `execute()` method
- Contains step-specific logic (display, selection, refinement)
- Self-contained and testable

### WorkflowOrchestrator
- Loads workflow definition
- Manages step execution order
- Handles step dependencies
- Manages global state (user_inputs, step_outputs_cache)

### API Providers
- BaseProvider (abstract)
- OpenAIProvider
- ClaudeProvider

### Core Modules (NEW)

Core modules extract common patterns used across multiple steps, dramatically reducing code duplication:

#### PromptEngine
Unified prompt construction with:
- Static + dynamic prompt combination
- $ref reference resolution
- Template variable substitution
- Special case handling (e.g., selected_idea structure)
- Refinement prompt building with history context

#### APIExecutor
Unified API execution with:
- Message building (text-only and multimodal with images)
- API call execution with cancellation support
- Response parsing
- JSON schema building helpers:
  - `build_simple_schema()` - Simple flat schemas
  - `build_nested_schema()` - Complex nested objects
  - `build_prompts_schema_with_limits()` - Schemas with maxLength constraints
  - `extract_character_limits()` - Extract limits from model configs

#### SelectionHelper
Reusable selection UI patterns:
- `select_single_from_list()` - Single item selection with validation
- `select_multiple_from_list()` - Multi-select with comma/space parsing
- `select_indices_from_range()` - Index selection without item list
- `get_number_input()` - Number input with range validation
- `confirm_action()` - Yes/no confirmation prompts

#### DisplayFormatter
Unified output formatting:
- `print_header()` / `print_section()` - Header/section formatting
- `print_prompts()` - Display prompts with character counts
- `print_video_prompts()` - Specialized video prompt display
- `print_music_prompts()` - Specialized music prompt display
- `print_options_list()` - Display numbered options
- `print_summary()` - Key-value pair summaries
- `print_success()` / `print_warning()` / `print_error()` - Status messages

#### RefinementMixin
Reusable refinement workflow:
- `refine_with_selection()` - Full interactive refinement with key selection
  1. Display current data
  2. User selects which keys to refine
  3. User provides feedback for each key
  4. Build refinement prompt with history
  5. Call API to generate refined content
  6. Return updated data with history entry
- `refine_with_full_feedback()` - Refinement with single feedback for all fields
- `add_history_entry()` / `get_refinement_history()` - History management

**Code Reduction**: Using these modules, Step2 was reduced from 468 lines to 264 lines (43.6% reduction).

## Step Responsibilities

### Step 1: User Selection
- Load/select aesthetic concepts
- Load/select ideas
- Collect user inputs (duration, etc.)

### Step 2: Image Prompt Generation
- Generate prompts for multiple models
- Display formatted prompts
- Support refinement with history tracking

### Step 3: Video Prompt Generation
- Image analysis
- Motion 2.0 and Midjourney Animate prompt generation
- Support refinement with history tracking

### Step 4: Text Generation
- Generate text sets
- Paragraph selection
- Voice distribution

### Step 5: Voice Generation
- Voice direction options
- ElevenLabs prompt generation

### Step 6: Music Generation
- Music direction options
- Two refinement methods (re-select, refine prompts)
- History tracking

### Step 7-8: TBD

## Shared State
- `user_inputs`: Dict containing all user selections and API responses
- `step_outputs_cache`: Dict caching loaded step outputs
- `workflow`: Loaded workflow definition
- `ws_folder`: Workspace folder path

## Traceability
Every extracted function/method includes a comment:
```python
# Copied from workflow_processor.py:1234-1250
def some_method(self):
    ...
```

## Migration Strategy
1. Leave original `workflow_processor.py` untouched
2. Build refactored version in parallel
3. Test against same workflow.json
4. Apply bug fixes to both codebases until migration complete
