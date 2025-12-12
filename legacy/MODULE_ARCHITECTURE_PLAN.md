# Module-Based Architecture Plan

## 1. Current Architecture Analysis

### Current Structure (Refactored Code)
```
refactor/
├── api/                    # AI provider abstractions
│   ├── base_provider.py
│   ├── openai_provider.py
│   └── claude_provider.py
├── core/                   # Reusable utilities
│   ├── api_executor.py     # API call wrapper
│   ├── prompt_engine.py    # Prompt building
│   ├── selection_helper.py # User input handling
│   ├── display_formatter.py # Output formatting
│   └── refinement_mixin.py # Refinement workflow
├── steps/                  # Step implementations
│   ├── base_step.py        # Common step logic
│   ├── step1.py            # Creative direction
│   ├── step2.py            # Image prompts
│   ├── step3.py            # Video prompts
│   ├── step4.py            # Text overlays
│   ├── step5.py            # Titles/descriptions
│   ├── step6.py            # Music generation
│   ├── step7.py            # Color combinations
│   └── step8.py            # Summary export
├── utils/                  # Helper functions
├── workflow_orchestrator.py # Workflow execution
└── main.py                 # Entry point
```

### Current Characteristics

**✅ Strengths:**
- Core modules are somewhat reusable (api_executor, prompt_engine, etc.)
- Steps have common base class (BaseStep)
- workflow.json defines step configurations
- Clean separation between orchestration and execution

**❌ Weaknesses for Modular Architecture:**
- **Steps are classes, not modules** - Each step is a Python class tied to specific workflow position
- **State is distributed** - `user_inputs` dict passed around, step outputs cached
- **Tight coupling** - Steps directly instantiate and call core modules
- **No plugin system** - Steps are hardcoded imports
- **Special-case logic** - Different handling for step2 vs step6 refinement
- **Embedded I/O** - File operations inside step classes
- **No module composition** - Can't build steps from smaller modules

---

## 2. Proposed Modular Architecture

### Vision: Plugin-Based Module System

```
modules/
├── core/
│   ├── module_interface.py      # Base Module interface
│   └── module_registry.py       # Module discovery/loading
├── api/
│   ├── api_call.py              # Generic API execution
│   └── image_encoder.py         # Base64 image encoding
├── prompt/
│   ├── template_builder.py      # Build from templates
│   ├── reference_resolver.py    # Resolve $ref variables
│   └── character_limiter.py     # Apply length constraints
├── io/
│   ├── save_json.py             # Save JSON to file
│   ├── load_json.py             # Load JSON from file
│   └── save_text.py             # Save text to file
├── user_interaction/
│   ├── select_from_list.py      # User selects from options
│   ├── select_multiple.py       # Multi-select
│   ├── text_input.py            # Get text input
│   └── confirm.py               # Yes/no confirmation
├── display/
│   ├── print_table.py           # Display data as table
│   ├── print_prompts.py         # Display prompts with formatting
│   ├── print_header.py          # Display section headers
│   └── print_colors.py          # Display color swatches
├── transformation/
│   ├── filter_by_key.py         # Extract specific keys
│   ├── map_fields.py            # Transform field names
│   └── merge_objects.py         # Combine data objects
└── workflow/
    ├── conditional.py           # If/else branching
    ├── loop.py                  # Repeat modules
    └── refinement_loop.py       # Interactive refinement

engine/
├── workflow_manager.py          # Orchestrator
├── state_manager.py             # Centralized state
├── parameter_resolver.py        # Map inputs/outputs
└── execution_pipeline.py        # Module chaining
```

### Key Principles

1. **Stateless Modules** - No internal state, pure functions
2. **Input/Output Contracts** - Each module declares what it needs/produces
3. **Single Responsibility** - Each module does ONE thing
4. **Composability** - Modules chain together via I/O contracts
5. **Discovery** - Modules auto-register via decorators/registry
6. **JSON-Driven** - Workflow entirely defined in JSON

---

## 3. Module Interface Design

### Base Module Interface

```python
from abc import ABC, abstractmethod
from typing import Dict, Any, List, Optional
from dataclasses import dataclass

@dataclass
class ModuleInput:
    """Defines a single input parameter"""
    name: str
    type: str  # 'string', 'number', 'object', 'array', 'file_path', etc.
    required: bool = True
    default: Any = None
    description: str = ""

@dataclass
class ModuleOutput:
    """Defines a single output value"""
    name: str
    type: str
    description: str = ""

class Module(ABC):
    """Base class for all modules"""

    @property
    @abstractmethod
    def module_id(self) -> str:
        """Unique module identifier (e.g., 'api.call', 'io.save_json')"""
        pass

    @property
    @abstractmethod
    def inputs(self) -> List[ModuleInput]:
        """Define input contract"""
        pass

    @property
    @abstractmethod
    def outputs(self) -> List[ModuleOutput]:
        """Define output contract"""
        pass

    @abstractmethod
    def execute(self, inputs: Dict[str, Any], context: 'ExecutionContext') -> Dict[str, Any]:
        """
        Execute module logic

        Args:
            inputs: Validated input parameters
            context: Execution context (logger, state, config)

        Returns:
            Dict mapping output names to values
        """
        pass

    def validate_inputs(self, inputs: Dict[str, Any]) -> bool:
        """Validate inputs match contract"""
        # Implementation...
        pass
```

### Example Module: API Call

```python
from modules.core.module_interface import Module, ModuleInput, ModuleOutput

class APICallModule(Module):
    """Generic API call module"""

    @property
    def module_id(self) -> str:
        return "api.call"

    @property
    def inputs(self) -> List[ModuleInput]:
        return [
            ModuleInput("prompt", "string", required=True, description="Prompt text"),
            ModuleInput("system_message", "string", required=False, description="System message"),
            ModuleInput("response_format", "object", required=False, description="JSON schema"),
            ModuleInput("include_image", "tuple", required=False, description="(base64, format)"),
        ]

    @property
    def outputs(self) -> List[ModuleOutput]:
        return [
            ModuleOutput("response", "object", description="API response JSON")
        ]

    def execute(self, inputs: Dict[str, Any], context) -> Dict[str, Any]:
        ai_provider = context.get_service('ai_provider')

        response = ai_provider.create_chat_completion(
            prompt=inputs['prompt'],
            system_message=inputs.get('system_message'),
            response_format=inputs.get('response_format'),
            include_image=inputs.get('include_image')
        )

        return {"response": response}
```

### Example Module: User Selection

```python
class SelectFromListModule(Module):
    """User selects from a list of options"""

    @property
    def module_id(self) -> str:
        return "user.select_from_list"

    @property
    def inputs(self) -> List[ModuleInput]:
        return [
            ModuleInput("options", "array", required=True, description="List of options"),
            ModuleInput("prompt_text", "string", required=True, description="Selection prompt"),
            ModuleInput("display_key", "string", required=False, default="name"),
        ]

    @property
    def outputs(self) -> List[ModuleOutput]:
        return [
            ModuleOutput("selected", "object", description="Selected option"),
            ModuleOutput("selected_index", "number", description="Index of selection")
        ]

    def execute(self, inputs: Dict[str, Any], context) -> Dict[str, Any]:
        logger = context.logger
        options = inputs['options']

        logger.info(inputs['prompt_text'])
        for i, opt in enumerate(options, 1):
            display = opt[inputs['display_key']] if isinstance(opt, dict) else str(opt)
            logger.info(f"{i}. {display}")

        while True:
            try:
                choice = int(input("Enter selection: "))
                if 1 <= choice <= len(options):
                    return {
                        "selected": options[choice - 1],
                        "selected_index": choice - 1
                    }
            except ValueError:
                logger.warning("Invalid input")
```

---

## 4. Workflow JSON Schema (New Format)

### Step Definition as Module Pipeline

```json
{
  "workflow": {
    "name": "video_content_generation",
    "version": "2.0",
    "state": {
      "storage": "file",
      "location": "./workflow_state.json"
    }
  },

  "steps": [
    {
      "step_id": "step1_creative_direction",
      "description": "Gather creative direction from user",

      "modules": [
        {
          "module_id": "user.text_input",
          "inputs": {
            "prompt": "Enter project name:"
          },
          "outputs": {
            "value": "project_name"
          }
        },
        {
          "module_id": "user.select_from_list",
          "inputs": {
            "prompt_text": "Select video duration:",
            "options": [
              {"label": "15 seconds", "value": 15},
              {"label": "30 seconds", "value": 30},
              {"label": "60 seconds", "value": 60}
            ],
            "display_key": "label"
          },
          "outputs": {
            "selected": "duration_selection",
            "selected.value": "duration"
          }
        },
        {
          "module_id": "prompt.template_builder",
          "inputs": {
            "template": "Generate 5 creative concepts for {duration}s video about {project_name}",
            "variables": {
              "duration": "$state.duration",
              "project_name": "$state.project_name"
            }
          },
          "outputs": {
            "prompt": "idea_prompt"
          }
        },
        {
          "module_id": "api.call",
          "inputs": {
            "prompt": "$module.idea_prompt",
            "system_message": "You are a creative director...",
            "response_format": {"type": "json_schema", "schema": {...}}
          },
          "outputs": {
            "response": "generated_ideas"
          }
        },
        {
          "module_id": "user.select_from_list",
          "inputs": {
            "options": "$module.generated_ideas.ideas",
            "prompt_text": "Select a creative concept:",
            "display_key": "idea_title"
          },
          "outputs": {
            "selected": "selected_idea"
          }
        },
        {
          "module_id": "io.save_json",
          "inputs": {
            "data": {
              "project_name": "$state.project_name",
              "duration": "$state.duration",
              "selected_idea": "$state.selected_idea"
            },
            "file_path": "./ws/step1_output.json"
          }
        }
      ]
    },

    {
      "step_id": "step2_image_prompts",
      "description": "Generate image prompts",

      "modules": [
        {
          "module_id": "prompt.template_builder",
          "inputs": {
            "template_file": "./templates/image_prompt_template.txt",
            "variables": {
              "selected_idea": "$state.selected_idea",
              "duration": "$state.duration"
            }
          },
          "outputs": {
            "prompt": "image_prompt"
          }
        },
        {
          "module_id": "api.call",
          "inputs": {
            "prompt": "$module.image_prompt",
            "response_format": {...}
          },
          "outputs": {
            "response": "image_prompts"
          }
        },
        {
          "module_id": "display.print_prompts",
          "inputs": {
            "prompts": "$module.image_prompts.prompts",
            "title": "IMAGE GENERATION PROMPTS"
          }
        },
        {
          "module_id": "workflow.refinement_loop",
          "inputs": {
            "current_data": "$module.image_prompts.prompts",
            "refinement_config": {
              "allow_reselect": false,
              "allow_refine": true
            }
          },
          "outputs": {
            "final_data": "final_image_prompts"
          }
        },
        {
          "module_id": "io.save_json",
          "inputs": {
            "data": "$state.final_image_prompts",
            "file_path": "./ws/step2_output.json"
          }
        }
      ]
    }
  ]
}
```

### Parameter Resolution Syntax

```
$state.key              - Get from workflow state
$module.output_name     - Get from previous module output
$step.step_id.key       - Get from specific step's output
$env.VAR_NAME           - Get from environment variable
$config.key             - Get from workflow config
```

---

## 5. State Management

### Centralized State Manager

```python
class StateManager:
    """Manages workflow state"""

    def __init__(self, storage_path: str = None):
        self.state = {}
        self.storage_path = storage_path
        self.step_outputs = {}  # {step_id: output_data}
        self.module_outputs = {}  # {module_index: output_data} per step

    def set(self, key: str, value: Any) -> None:
        """Set a state variable"""
        self.state[key] = value

    def get(self, key: str, default: Any = None) -> Any:
        """Get a state variable"""
        return self.state.get(key, default)

    def save_step_output(self, step_id: str, data: Dict[str, Any]) -> None:
        """Save step output"""
        self.step_outputs[step_id] = data
        if self.storage_path:
            self._persist_to_disk()

    def get_step_output(self, step_id: str) -> Dict[str, Any]:
        """Get step output"""
        return self.step_outputs.get(step_id, {})

    def _persist_to_disk(self) -> None:
        """Save state to disk"""
        with open(self.storage_path, 'w') as f:
            json.dump({
                'state': self.state,
                'step_outputs': self.step_outputs
            }, f, indent=2)
```

### Parameter Resolver

```python
class ParameterResolver:
    """Resolves parameter references like $state.key, $module.output"""

    def __init__(self, state_manager: StateManager):
        self.state = state_manager

    def resolve(self, value: Any, module_outputs: Dict[str, Any]) -> Any:
        """
        Recursively resolve parameter references

        Args:
            value: Value to resolve (can be string, dict, list)
            module_outputs: Outputs from previous modules in this step

        Returns:
            Resolved value
        """
        if isinstance(value, str):
            return self._resolve_string(value, module_outputs)
        elif isinstance(value, dict):
            return {k: self.resolve(v, module_outputs) for k, v in value.items()}
        elif isinstance(value, list):
            return [self.resolve(item, module_outputs) for item in value]
        else:
            return value

    def _resolve_string(self, value: str, module_outputs: Dict) -> Any:
        """Resolve a string reference"""
        if not value.startswith('$'):
            return value

        parts = value[1:].split('.', 1)
        scope = parts[0]
        path = parts[1] if len(parts) > 1 else None

        if scope == 'state':
            obj = self.state.state
        elif scope == 'module':
            obj = module_outputs
        elif scope == 'step':
            step_id = path.split('.', 1)[0]
            obj = self.state.get_step_output(step_id)
            path = path.split('.', 1)[1] if '.' in path else None
        else:
            return value

        # Navigate path
        if path:
            for key in path.split('.'):
                obj = obj.get(key) if isinstance(obj, dict) else obj

        return obj
```

---

## 6. Workflow Execution Engine

### Workflow Manager

```python
class WorkflowManager:
    """Orchestrates module execution"""

    def __init__(self, workflow_json: str, state_path: str = None):
        self.workflow = self._load_workflow(workflow_json)
        self.state = StateManager(state_path)
        self.resolver = ParameterResolver(self.state)
        self.registry = ModuleRegistry()
        self.context = ExecutionContext(self.state, self.resolver)

    def run(self) -> bool:
        """Execute the workflow"""
        for step_config in self.workflow['steps']:
            success = self._execute_step(step_config)
            if not success:
                return False
        return True

    def _execute_step(self, step_config: Dict) -> bool:
        """Execute a single step (pipeline of modules)"""
        step_id = step_config['step_id']
        modules = step_config['modules']

        module_outputs = {}

        for i, module_config in enumerate(modules):
            module_id = module_config['module_id']
            module = self.registry.get_module(module_id)

            # Resolve inputs
            raw_inputs = module_config.get('inputs', {})
            resolved_inputs = self.resolver.resolve(raw_inputs, module_outputs)

            # Execute module
            try:
                outputs = module.execute(resolved_inputs, self.context)
            except Exception as e:
                self.context.logger.error(f"Module {module_id} failed: {e}")
                return False

            # Map outputs to state
            output_mapping = module_config.get('outputs', {})
            for module_output_key, state_key in output_mapping.items():
                # Support nested paths like "selected.value"
                value = self._get_nested_value(outputs, module_output_key)
                self.state.set(state_key, value)

            # Store for next modules in pipeline
            module_outputs.update(outputs)

        # Save step output
        self.state.save_step_output(step_id, module_outputs)

        return True
```

---

## 7. Implementation Plan

### Phase 1: Foundation (Week 1)
**Goal:** Build core module system

- [ ] Create module interface (`Module`, `ModuleInput`, `ModuleOutput`)
- [ ] Implement `ModuleRegistry` with auto-discovery
- [ ] Build `StateManager` with file persistence
- [ ] Implement `ParameterResolver` for $state/$module references
- [ ] Create `ExecutionContext` wrapper
- [ ] Write unit tests for core system

**Deliverables:**
- `engine/module_interface.py`
- `engine/module_registry.py`
- `engine/state_manager.py`
- `engine/parameter_resolver.py`
- `engine/execution_context.py`
- Test suite

### Phase 2: Basic Modules (Week 2)
**Goal:** Create essential building blocks

- [ ] **I/O Modules:**
  - `io.save_json` - Save JSON to file
  - `io.load_json` - Load JSON from file
  - `io.save_text` - Save text file

- [ ] **User Interaction Modules:**
  - `user.text_input` - Get text input
  - `user.select_from_list` - Single selection
  - `user.confirm` - Yes/no confirmation

- [ ] **Display Modules:**
  - `display.print_header` - Section headers
  - `display.print_text` - Simple text output

- [ ] **Transformation Modules:**
  - `transform.extract_keys` - Get specific keys from object
  - `transform.merge` - Merge multiple objects

**Deliverables:**
- 10+ basic modules
- Module documentation
- Example workflows

### Phase 3: API & Prompt Modules (Week 2-3)
**Goal:** AI interaction modules

- [ ] **API Modules:**
  - `api.call` - Generic API execution
  - `api.image_encoder` - Base64 encoding

- [ ] **Prompt Modules:**
  - `prompt.template_builder` - Build from templates
  - `prompt.reference_resolver` - Resolve $ref
  - `prompt.character_limiter` - Apply limits

**Deliverables:**
- AI integration modules
- Prompt building pipeline
- Schema validation

### Phase 4: Advanced Display Modules (Week 3)
**Goal:** Complex UI modules

- [ ] `display.print_table` - Formatted tables
- [ ] `display.print_prompts` - Prompt formatting
- [ ] `display.print_colors` - Color swatches with ANSI
- [ ] `display.print_music_prompts` - Music prompt display

**Deliverables:**
- Display modules matching original script output
- ANSI color support
- Table formatting utilities

### Phase 5: Workflow Control Modules (Week 3-4)
**Goal:** Flow control and composition

- [ ] `workflow.conditional` - If/else branching
- [ ] `workflow.loop` - Iteration
- [ ] `workflow.refinement_loop` - Interactive refinement
- [ ] `workflow.parallel` - Parallel execution

**Deliverables:**
- Control flow modules
- Refinement system
- Conditional logic

### Phase 6: Workflow Manager (Week 4)
**Goal:** Full orchestration engine

- [ ] Implement `WorkflowManager`
- [ ] JSON schema validation
- [ ] Error handling & recovery
- [ ] Logging & debugging
- [ ] Resume capability

**Deliverables:**
- Complete workflow engine
- CLI interface
- Configuration system

### Phase 7: Migration (Week 5)
**Goal:** Convert existing workflow

- [ ] Translate step1 to module pipeline
- [ ] Translate step2 to module pipeline
- [ ] Continue for all 8 steps
- [ ] Test end-to-end
- [ ] Compare outputs with original

**Deliverables:**
- New workflow.json (module-based)
- All workflows migrated
- Validation tests

### Phase 8: Polish & Documentation (Week 5-6)
**Goal:** Production ready

- [ ] Comprehensive documentation
- [ ] Module development guide
- [ ] Example custom modules
- [ ] Performance optimization
- [ ] Error message improvements

---

## 8. Comparison: Current vs Proposed

| Aspect | Current (Refactored) | Proposed (Modular) |
|--------|---------------------|-------------------|
| **Architecture** | Step-based classes | Plugin-based modules |
| **State** | Distributed (user_inputs dict) | Centralized (StateManager) |
| **Coupling** | Steps import core modules | Modules are independent |
| **Extensibility** | Add new step class | Drop in new module file |
| **Composition** | Fixed step sequence | JSON-defined pipelines |
| **Reusability** | Core modules reusable | Everything reusable |
| **Testing** | Test entire steps | Test individual modules |
| **Configuration** | workflow.json for data | workflow.json for composition |
| **I/O** | Embedded in steps | Dedicated I/O modules |
| **Flexibility** | Fixed workflow structure | Arbitrary module chains |

---

## 9. Benefits & Challenges

### Benefits ✅

1. **True Modularity** - Each piece does ONE thing
2. **Plug & Play** - Drop in new modules without code changes
3. **Composability** - Build complex workflows from simple parts
4. **Testability** - Test modules in isolation
5. **Reusability** - Use modules across different workflows
6. **Flexibility** - Rearrange workflow via JSON
7. **Discoverability** - Module registry shows available building blocks
8. **Separation of Concerns** - Logic vs Configuration
9. **Easier Debugging** - Isolated module failures
10. **Version Control** - Module versions can be tracked

### Challenges ⚠️

1. **More Initial Work** - Need to build the engine first
2. **Learning Curve** - New concepts for developers
3. **Debugging Complexity** - Tracing through module chains
4. **Performance Overhead** - Parameter resolution costs
5. **Schema Verbosity** - JSON workflows can get large
6. **Error Messages** - Need good context for module failures
7. **State Management** - Careful design needed
8. **Migration Effort** - Converting existing workflows

---

## 10. Recommendation

### ✅ **Start Fresh Project**

**Reasons:**
1. **Clean Slate** - No legacy constraints
2. **Different Paradigm** - Architecture is fundamentally different
3. **Easier Testing** - Build tests from ground up
4. **Keep Working Version** - Refactored code stays functional
5. **Gradual Migration** - Can port workflows one at a time
6. **Learning Experience** - Better understanding through rebuild

### Project Structure

```
modular-workflow/
├── engine/                 # Core workflow engine
│   ├── module_interface.py
│   ├── module_registry.py
│   ├── state_manager.py
│   ├── parameter_resolver.py
│   ├── execution_context.py
│   └── workflow_manager.py
├── modules/               # Module library
│   ├── api/
│   ├── io/
│   ├── user/
│   ├── display/
│   ├── transform/
│   ├── prompt/
│   └── workflow/
├── workflows/             # Workflow definitions
│   ├── video_generation.json
│   └── templates/
├── tests/                # Tests
│   ├── test_engine/
│   └── test_modules/
├── examples/             # Example workflows & modules
├── docs/                 # Documentation
├── cli.py               # CLI interface
└── config.py            # Configuration
```

### Phased Approach

1. **Phase 1-2** - Build foundation + basic modules (2 weeks)
2. **Test** - Validate with simple workflow
3. **Phase 3-5** - Build remaining modules (2 weeks)
4. **Phase 6** - Complete engine (1 week)
5. **Phase 7** - Migrate workflows (1 week)
6. **Phase 8** - Polish (1 week)

**Total: ~6-7 weeks**

---

## 11. Next Steps

### Immediate Actions

1. **Create new repo** - `modular-workflow` or similar
2. **Set up project structure** - Folders, requirements.txt, etc.
3. **Define module interface** - Start with `Module` base class
4. **Build one complete example** - Simple workflow end-to-end
5. **Get feedback** - Validate approach before scaling

### First Milestone: "Hello World" Workflow

A simple workflow that:
1. Gets user name (user.text_input)
2. Builds greeting prompt (prompt.template_builder)
3. Calls API (api.call)
4. Displays result (display.print_text)
5. Saves output (io.save_json)

This proves:
- ✅ Module interface works
- ✅ State management works
- ✅ Parameter resolution works
- ✅ Workflow execution works
- ✅ JSON-driven composition works

---

## 12. Questions to Consider

Before starting, we should decide:

1. **Module Discovery** - Auto-scan directories or explicit registration?
2. **Type Validation** - Runtime type checking for inputs/outputs?
3. **Async Support** - Should modules support async execution?
4. **Error Recovery** - Retry policies, fallbacks, checkpoints?
5. **Parallel Execution** - Run modules in parallel when possible?
6. **Caching** - Cache module outputs to avoid re-execution?
7. **Versioning** - Track module versions in workflow.json?
8. **Hot Reload** - Reload modules without restarting?
9. **Schema Evolution** - How to handle module contract changes?
10. **Testing Strategy** - Unit tests, integration tests, workflow tests?

---

## Conclusion

This modular architecture represents a significant improvement in:
- Flexibility
- Maintainability
- Testability
- Extensibility
- Reusability

While it requires substantial upfront work, the long-term benefits are compelling. Starting fresh is recommended to avoid being constrained by the current architecture.

The key insight: **workflows should be data (JSON), not code (Python classes)**.
