# Split Version of workflow_processor.py

This folder contains the original `workflow_processor.py` split into manageable chunks for easier navigation and maintenance.

**⚠️ Important**: This is NOT a refactor - the code logic is identical to the original. This is just a file split for better organization.

## File Structure

| File | Lines | Description |
|------|-------|-------------|
| **helpers.py** | 39 | Helper utilities (ValidationRerunRequested, ConditionalFormatter, timer_worker) |
| **ai_providers.py** | 496 | AI provider classes (AIProvider, OpenAIProvider, ClaudeProvider) |
| **workflow_processor.py** | 6,158 | Main WorkflowProcessor class with all step processing logic |
| **main.py** | 36 | Entry point with main() function and argument parsing |

## Usage

Run the split version exactly like the original:

```bash
cd split
python main.py --workflow_template ../workflow.json --project_folder ../test -v -afr
```

All command-line arguments work the same:
- `-v` or `--verbose`: Enable verbose logging
- `-afr` or `--ask-for-refinement`: Enable prompt refinement
- `--ai-config`: Path to AI config file

## File Organization

### helpers.py
- `ValidationRerunRequested`: Exception for validation rerun requests
- `ConditionalFormatter`: Custom logging formatter with colors
- `timer_worker()`: Timer thread worker for time tracking

### ai_providers.py
- `AIProvider`: Abstract base class for AI providers
- `OpenAIProvider`: OpenAI API implementation
- `ClaudeProvider`: Anthropic Claude API implementation

### workflow_processor.py
- `WorkflowProcessor`: Main class containing:
  - Step processing methods (`_process_step1_selection()`, etc.)
  - Prompt generation and refinement
  - Validation and output management
  - User interaction methods

### main.py
- `main()`: Entry point function
- Argument parsing setup
- Logger configuration
- WorkflowProcessor initialization

## Benefits of This Split

1. **Easier Navigation**: Find specific functionality quickly
2. **Better Code Organization**: Related code grouped together
3. **Easier Debugging**: Smaller files are easier to read
4. **Maintainability**: Changes to AI providers don't affect main workflow logic
5. **Same Functionality**: All features work exactly as before

## Comparison with Original

- **Original**: 1 file, 6,690 lines
- **Split**: 4 files, 6,729 lines (39 lines added for imports/headers)
- **Logic**: 100% identical - no refactoring done

## Testing

All syntax has been verified. The split version should work identically to the original.
