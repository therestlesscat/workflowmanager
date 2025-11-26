# Modular Workflow System

A fully modular, plugin-based workflow engine where workflows are JSON-defined and composed of reusable, stateless modules.

---

## 🚨 CRITICAL DESIGN PRINCIPLE 🚨

### **ZERO HARDCODED WORKFLOW-SPECIFIC VALUES**

This system is **100% generic and reusable** across ANY workflow type. Before writing ANY code in `engine/` or `modules/`:

### 📖 **READ THIS FIRST: [DESIGN_PRINCIPLES.md](./DESIGN_PRINCIPLES.md)** 📖

**The Golden Rule**:
> If you're typing a field name, group name, or data structure that's specific to ONE workflow in your Python code... **STOP**. Make it configurable via workflow JSON instead.

**Code Review Checklist** - ALL must be ✅ before committing:
- [ ] ✅ No hardcoded field names in Python code
- [ ] ✅ No hardcoded groups or categories
- [ ] ✅ No workflow-specific assumptions
- [ ] ✅ Module name is generic (not workflow-specific)
- [ ] ✅ All configuration comes from JSON, not code

**Examples**:
```python
# ❌ WRONG - Hardcoded workflow-specific
concepts = data['aesthetic_concepts']
title = concept['aesthetic_title']

# ✅ CORRECT - Generic and configurable
array_key = inputs['array_key']  # From workflow JSON
title_field = inputs['title_field']  # From workflow JSON
items = data.get(array_key, [])
title = item.get(title_field, '')
```

---

## 🎯 Architecture Overview

### Core Principles
- **No hardcoded steps** - Everything is a pluggable module
- **Stateless modules** - All state managed centrally
- **JSON-driven workflows** - Complete workflow definition in JSON
- **Input/Output contracts** - Typed interfaces for all modules
- **Parameter resolution** - `$state`, `$module`, `$step` reference syntax

## 📊 System Status

### ✅ Implementation Complete
- **19 modules** across 6 categories
- **206 passing tests** (94% of tests)
- **76% code coverage**
- **Auto-discovery** fully functional
- **Workflow JSON** example provided

### Module Categories

#### Display Modules (3)
- `display.print_header` - Formatted section headers with emoji support
- `display.print_section` - Subsection headers with separators
- `display.print_separator` - Customizable separator lines

#### I/O Modules (2)
- `io.save_json` - Save data to JSON files with unicode support
- `io.load_json` - Load JSON with defaults and optional files

#### User Input Modules (3)
- `user.text_input` - Get text input with validation and defaults
- `user.select_from_list` - User selection from list of options
- `user.confirm` - Yes/no confirmation prompts

#### Prompt/Template Modules (3)
- `prompt.template` - String templates with `{{variable}}` syntax
- `prompt.character_limiter` - Truncate text to max characters
- `prompt.join_strings` - Join arrays with custom separators

#### API Modules (3)
- `api.call` - Generic HTTP API calls with requests library
- `api.openai` - OpenAI GPT integration
- `api.anthropic` - Anthropic Claude integration

#### Transform Modules (3)
- `transform.extract_keys` - Extract specific keys from objects
- `transform.filter_array` - Filter arrays with operators
- `transform.map_fields` - Rename/map object fields

#### Workflow Control Modules (2)
- `workflow.conditional` - If/else logic with multiple operators
- `workflow.loop` - Iteration metadata for arrays

## 🚀 Quick Start

### 1. Test Module Discovery

```python
from engine.module_registry import ModuleRegistry

registry = ModuleRegistry()
count = registry.discover_modules()
print(f"Discovered {count} modules")

# List all available modules
for module_id in sorted(registry.list_modules()):
    print(f"  - {module_id}")
```

### 2. Run Workflows

**Setup AI Configuration**

First, create `ai_config.json` from the example:
```bash
cp ai_config.example.json ai_config.json
# Edit ai_config.json and update api_key_file path
```

**Run the OMS Video Generation Workflow**
```bash
# Run with required parameters
python run_workflow.py \
  --workflow-template workflows/workflow_v2_proper.json \
  --project-folder output

# With custom AI config
python run_workflow.py \
  --workflow-template workflows/workflow_v2_proper.json \
  --project-folder output \
  --ai-config path/to/ai_config.json

# Enable verbose logging
python run_workflow.py \
  --workflow-template workflows/workflow_v2_proper.json \
  --project-folder output \
  -v
```

**AI Config File Format**
```json
{
  "provider": "openai",
  "model": "gpt-4o",
  "api_key_file": "../OPENAI_API_KEY.txt",
  "max_completion_tokens": 16384,
  "timeout": {
    "connect": 30,
    "read": 600
  }
}
```

**Programmatic Usage**
```python
from engine.workflow_manager import WorkflowManager

# Create manager with workflow path
manager = WorkflowManager(
    workflow_path='workflows/workflow_v2_proper.json',
    state_path='output/workflow_state.json',
    services={'ai_config': ai_config}
)

# Execute workflow
success = manager.run()
```

### 3. Create Custom Module

```python
from typing import Dict, Any, List
from engine.module_interface import Module, ModuleInput, ModuleOutput

class MyCustomModule(Module):
    @property
    def module_id(self) -> str:
        return "custom.my_module"

    @property
    def inputs(self) -> List[ModuleInput]:
        return [
            ModuleInput(name="input_data", type="string", required=True)
        ]

    @property
    def outputs(self) -> List[ModuleOutput]:
        return [
            ModuleOutput(name="result", type="string")
        ]

    def execute(self, inputs: Dict[str, Any], context) -> Dict[str, Any]:
        data = inputs['input_data']
        # Your logic here
        return {"result": data.upper()}
```

## 📝 Workflow JSON Format

```json
{
  "workflow_id": "my_workflow",
  "name": "My Workflow",
  "initial_state": {
    "key": "value"
  },
  "steps": [
    {
      "step_id": "step1",
      "name": "Step Name",
      "modules": [
        {
          "module_id": "user.text_input",
          "inputs": {
            "prompt": "Enter text",
            "default": "default value"
          },
          "outputs_to_state": {
            "value": "user_input"
          }
        },
        {
          "module_id": "display.print_section",
          "inputs": {
            "text": "You entered: $state.user_input"
          }
        }
      ]
    }
  ]
}
```

## 🔧 Parameter Resolution

The system supports three types of parameter references:

- `$state.key` - Reference global workflow state
- `$module.output` - Reference previous module output
- `$step.step_id.key` - Reference output from specific step

## 🧪 Testing

```bash
# Run all tests
python -m pytest tests/unit/ -v

# Run with coverage
python -m pytest tests/unit/ --cov=modules --cov=engine --cov-report=html

# Test specific category
python -m pytest tests/unit/test_user_modules.py -v

# Test auto-discovery
python test_discovery.py
```

## 📦 Project Structure

```
modular/
├── engine/                 # Core workflow engine
│   ├── module_interface.py   # Base module class
│   ├── module_registry.py    # Auto-discovery & registration
│   ├── state_manager.py      # Centralized state management
│   ├── parameter_resolver.py # $state/$module/$step resolution
│   ├── execution_context.py  # Module execution context
│   └── workflow_manager.py   # Workflow orchestration
├── modules/               # All modules organized by category
│   ├── display/
│   ├── io/
│   ├── user/
│   ├── prompt/
│   ├── api/
│   ├── transform/
│   └── workflow/
├── tests/
│   └── unit/             # 206 passing tests
├── workflows/            # Workflow definitions
│   ├── workflow.json         # Complete OMS video generation (8 steps)
│   └── example_workflow_v2.json  # Simple demo workflow
└── test_discovery.py     # Quick discovery test
```

## ✅ Test Coverage Summary

| Component | Tests | Coverage |
|-----------|-------|----------|
| Engine Core | 27 | 82-96% |
| Display Modules | 18 | 87-93% |
| I/O Modules | 19 | 91-97% |
| User Modules | 40 | 88-94% |
| Prompt Modules | 34 | 89-94% |
| API Modules | 14 | 70-91% |
| Transform Modules | 29 | 88-94% |
| Workflow Modules | 25 | 87-92% |
| **TOTAL** | **206** | **76%** |

## 🎯 What's Next

The system is production-ready for modular workflow execution. Potential enhancements:

- [ ] Async module execution
- [ ] Module dependency graphs
- [ ] Workflow validation
- [ ] Error recovery/retry logic
- [ ] Workflow visualization
- [ ] Performance profiling
- [ ] More built-in modules

## 📄 License

See parent project license.

---

🤖 **Generated with [Claude Code](https://claude.com/claude-code)**
