# Quick Start Guide

## Installation

No installation needed - just ensure you have:
- Python 3.7+
- Required packages: `openai`, `anthropic`, `pynput`, `colorlog`, `Pillow`

```bash
pip install openai anthropic pynput colorlog Pillow
```

## Environment

Set your API keys:
```bash
export OPENAI_API_KEY="your-openai-key"
export ANTHROPIC_API_KEY="your-claude-key"
```

## Run

```bash
cd d:\openai\refactor
python main.py --workflow_template ../workflow.json --project_folder ../project
```

## Common Commands

### Basic Run
```bash
python main.py --workflow_template ../workflow.json --project_folder ../myproject
```

### With Refinement
```bash
python main.py --workflow_template ../workflow.json --project_folder ../myproject --ask-for-refinement
```

### Verbose Output
```bash
python main.py --workflow_template ../workflow.json --project_folder ../myproject --verbose
```

### Use Claude Instead of OpenAI
```bash
python main.py --workflow_template ../workflow.json --project_folder ../myproject --provider claude
```

### All Options
```bash
python main.py \
  --workflow_template ../workflow.json \
  --project_folder ../myproject \
  --provider openai \
  --model gpt-4o-2024-08-06 \
  --ask-for-refinement \
  --verbose
```

## During Execution

- **Ctrl+Q**: Cancel workflow at any time
- **Multiline input**: Type feedback, press Enter on empty line to submit
- **Refinement**: Choose prompts to refine, provide feedback, iterate

## File Locations

- **Workflow definition**: `../workflow.json`
- **Output files**: `<project_folder>/ws/step_stepN_output.json`
- **Logs**: Displayed in terminal

## Help

```bash
python main.py --help
```

## Full Documentation

- `README.md` - Complete usage guide
- `DESIGN.md` - Architecture overview
- `SUMMARY.md` - Refactoring summary
- `PROGRESS.md` - Implementation details

## Troubleshooting

**Import errors**: Make sure you're in the refactor directory
```bash
cd d:\openai\refactor
```

**API errors**: Check your API keys are set
```bash
echo $OPENAI_API_KEY
echo $ANTHROPIC_API_KEY
```

**File not found**: Use absolute or correct relative paths
```bash
# Good
python main.py --workflow_template d:/openai/workflow.json --project_folder d:/openai/project

# Also good (from refactor directory)
python main.py --workflow_template ../workflow.json --project_folder ../project
```

## Example Session

```bash
$ cd d:\openai\refactor
$ python main.py --workflow_template ../workflow.json --project_folder ../test --ask-for-refinement

================================================================================
WORKFLOW PROCESSOR (Refactored Version)
================================================================================
Workflow: ../workflow.json
Project: ../test
Provider: openai
Refinement: Enabled
================================================================================
✓ Loaded workflow from ../workflow.json
💡 Press Ctrl+Q to cancel the workflow at any time

================================================================================
STARTING WORKFLOW
================================================================================
Project folder: ../test
Workspace folder: ../test/ws
Steps: 8

================================================================================
STEP 1: USER SELECTIONS
================================================================================

[... workflow executes ...]
```

That's it! You're ready to go. 🚀
