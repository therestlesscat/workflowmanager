# Workflow Processor - Refactored Version

A modular, maintainable refactoring of the original `workflow_processor.py`.

## Quick Start

```bash
cd d:\openai\refactor
python main.py --workflow_template ../workflow.json --project_folder ../project
```

## Features

✅ **Modular Architecture**: Each step is a self-contained class
✅ **Full Traceability**: All code includes source line references
✅ **Refinement Support**: Steps 2, 3, 6 support iterative refinement
✅ **Character Limits**: Dynamically enforced from workflow.json
✅ **Cancellation**: Ctrl+Q to cancel at any time
✅ **Dual Providers**: OpenAI and Claude support

## Directory Structure

```
refactor/
├── steps/
│   ├── base_step.py        # Base class with common functionality
│   ├── step1.py            # User selections
│   ├── step2.py            # Image prompts (with refinement)
│   ├── step3.py            # Video prompts (with refinement)
│   ├── step4.py            # Text generation
│   ├── step5.py            # Voice generation
│   ├── step6.py            # Music generation (dual refinement)
│   ├── step7.py            # Additional processing
│   └── step8.py            # Final processing
├── api/
│   ├── base_provider.py    # Abstract API interface
│   ├── openai_provider.py  # OpenAI implementation
│   └── claude_provider.py  # Claude implementation
├── utils/
│   ├── logging_utils.py    # Logging configuration
│   ├── json_utils.py       # JSON parsing helpers
│   └── input_utils.py      # User input helpers
├── workflow_orchestrator.py # Main controller
├── main.py                  # Entry point
├── DESIGN.md                # Architecture documentation
├── PROGRESS.md              # Implementation progress
└── README.md                # This file
```

## Usage

### Basic Usage

```bash
python main.py \
  --workflow_template ../workflow.json \
  --project_folder ../project
```

### With Refinement

```bash
python main.py \
  --workflow_template ../workflow.json \
  --project_folder ../project \
  --ask-for-refinement
```

### Using Claude

```bash
python main.py \
  --workflow_template ../workflow.json \
  --project_folder ../project \
  --provider claude
```

### Verbose Logging

```bash
python main.py \
  --workflow_template ../workflow.json \
  --project_folder ../project \
  --verbose
```

### Custom Model

```bash
python main.py \
  --workflow_template ../workflow.json \
  --project_folder ../project \
  --provider openai \
  --model gpt-4o-mini
```

## Command Line Options

| Option | Required | Default | Description |
|--------|----------|---------|-------------|
| `--workflow_template` | Yes | - | Path to workflow.json |
| `--project_folder` | Yes | - | Output folder path |
| `--provider` | No | `openai` | AI provider (`openai` or `claude`) |
| `--model` | No | Provider default | Specific model to use |
| `--verbose` | No | `False` | Enable verbose logging |
| `--ask-for-refinement` | No | `False` | Enable refinement for steps 2, 3, 6 |

## Key Classes

### WorkflowOrchestrator

Main controller that:
- Loads workflow.json
- Manages shared state (user_inputs, cache)
- Executes steps in sequence
- Handles cancellation (Ctrl+Q)

### BaseStep

Abstract base class providing:
- Step output construction/validation
- Reference resolution (`$ref` support)
- File I/O with cache management
- Common utilities

### Step Classes

Each step inherits from `BaseStep`:

**Step1**: User selections (aesthetic, idea, duration, etc.)
**Step2**: Image prompt generation with refinement
**Step3**: Video prompt generation with refinement
**Step4**: Text generation with paragraph selection
**Step5**: Voice generation
**Step6**: Music generation with dual refinement
**Step7**: Additional processing (placeholder)
**Step8**: Final processing (placeholder)

### Refinement Support

Steps 2, 3, and 6 support refinement:

**Step 2 & 3**: Select prompts → Provide feedback → API refines with history
**Step 6**: Two methods:
1. Re-select different music option
2. Refine prompts with feedback

All refinements track full history with timestamps.

## Refinement Features

### Multiline Feedback
Press Enter on an empty line to submit:
```
What changes do you want?
(Press Enter on an empty line to submit)

> Make it more vibrant
> Add more detail about lighting
>
```

### History Tracking
Each refinement iteration stores:
- Iteration number and timestamp
- Feedback provided
- Previous prompts
- Refined prompts

### Character Limits
Automatically enforced from workflow.json:
- Step 2: PHOENIX_1_0_A and LEONARDO_ANIME_XL_A (1500 chars)
- Step 3: Motion 2.0 all fields (1500 chars each)

Limits applied in both:
- Prompt instructions to AI
- JSON schema `maxLength` constraints

## Cancellation

Press **Ctrl+Q** at any time to cancel the workflow:
```
⚠️  Workflow cancellation requested (Ctrl+Q)
```

The workflow will stop gracefully at the next checkpoint.

## Environment Variables

Required:
```bash
export OPENAI_API_KEY="your-key-here"      # For OpenAI provider
export ANTHROPIC_API_KEY="your-key-here"   # For Claude provider
```

## Code Traceability

Every extracted method includes source line references:

```python
# Copied from workflow_processor.py:1106-1204
def _call_refinement_api(self, ...):
    ...
```

This allows applying bug fixes to both codebases until migration is complete.

## Comparison with Original

| Feature | Original | Refactored |
|---------|----------|------------|
| Lines of code | 5300+ | Modular (largest file: ~400 lines) |
| Step separation | Single file | 8 separate step classes |
| Testability | Difficult | Each step independently testable |
| Refinement logic | Inline | Reusable base class methods |
| Traceability | N/A | Full line number documentation |

## Development

### Adding a New Step

1. Create `steps/stepN.py` inheriting from `BaseStep`
2. Implement `execute()` method
3. Add to `STEP_CLASSES` in `workflow_orchestrator.py`
4. Update `steps/__init__.py`

### Adding Refinement to a Step

1. Add `ask_for_refinement` parameter to `__init__`
2. Implement `_refine_prompts()` method
3. Call refinement in execute loop
4. Track history with timestamps

### Running Tests

```bash
# TODO: Add test suite
python -m pytest tests/
```

## Migration Strategy

1. **Keep original working**: Don't touch `workflow_processor.py`
2. **Test refactored version**: Run both and compare outputs
3. **Apply bug fixes to both**: Use line number comments for sync
4. **Gradual migration**: Once confident, switch to refactored version

## Known Limitations

- Step 7 and 8 are placeholders (implement as needed)
- No unit tests yet (add as needed)
- Assumes workflow.json structure doesn't change significantly

## Future Enhancements

- [ ] Add comprehensive test suite
- [ ] Support for async API calls
- [ ] Progress bar for long-running steps
- [ ] Resume from checkpoint
- [ ] Dry-run mode
- [ ] Step dependency validation

## License

Same as original `workflow_processor.py`
