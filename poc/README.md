# Modular Workflow System - Proof of Concept

This is a proof-of-concept for a fully modular, plugin-based workflow system where workflows are defined in JSON and composed of reusable, stateless modules.

## Key Concepts

### 1. Modules
- **Stateless** - No internal state, pure functions
- **Input/Output Contracts** - Declare what they need and produce
- **Single Responsibility** - Each does ONE thing well
- **Composable** - Chain together via parameter passing

### 2. Workflows
- **JSON-Defined** - Workflows are data, not code
- **Steps as Pipelines** - Each step is a sequence of modules
- **Parameter Resolution** - Automatic resolution of `$state`, `$module`, `$step` references
- **Centralized State** - All data flows through StateManager

### 3. Architecture

```
Engine (Core System):
├── module_interface.py      - Base Module class
├── module_registry.py       - Module discovery/lookup
├── state_manager.py         - Centralized state storage
├── parameter_resolver.py    - Resolve $state/$module/$step references
├── execution_context.py     - Context passed to modules
└── workflow_manager.py      - Orchestrates execution

Modules (Plugins):
├── user/
│   └── text_input.py        - Get text from user
├── prompt/
│   └── template.py          - Build text from template
├── display/
│   └── print_text.py        - Display text to console
└── io/
    └── save_json.py         - Save data to JSON file
```

## POC Demo: Hello World Workflow

The `hello_world.json` workflow demonstrates:

1. **User Input** - Get user's name
2. **Template Building** - Create personalized greeting
3. **Display** - Show result to user
4. **File I/O** - Save to JSON

### Workflow Flow:

```
[user.text_input]
  ↓ (stores "user_name" in state)
[prompt.template] (uses $state.user_name)
  ↓ (stores "greeting" in state)
[display.print_text] (uses $state.greeting)
  ↓
[io.save_json] (uses $state.user_name and $state.greeting)
```

## Running the POC

```bash
# From the openai/ directory
python poc/run_workflow.py poc/workflows/hello_world.json
```

### Expected Output:

```
================================================================================
Starting workflow: hello_world
================================================================================

────────────────────────────────────────────────────────────────────────────────
Step: step1_get_user_info
Description: Get user's name
────────────────────────────────────────────────────────────────────────────────

What is your name? [World]: Alice

────────────────────────────────────────────────────────────────────────────────
Step: step2_build_greeting
Description: Build personalized greeting
────────────────────────────────────────────────────────────────────────────────

────────────────────────────────────────────────────────────────────────────────
Step: step3_display_result
Description: Display greeting to user
────────────────────────────────────────────────────────────────────────────────

================================================================================
GENERATED GREETING
================================================================================
Hello, Alice! Welcome to the modular workflow system.

────────────────────────────────────────────────────────────────────────────────
Step: step4_save_output
Description: Save result to file
────────────────────────────────────────────────────────────────────────────────

✓ Saved JSON to: ./poc/output/hello_world_result.json

================================================================================
Workflow completed successfully!
================================================================================
```

## What This Proves

### ✅ Module Interface Works
- Modules declare inputs/outputs
- Validation works
- Execution works

### ✅ State Management Works
- Centralized state storage
- State persists to disk
- Step outputs tracked

### ✅ Parameter Resolution Works
- `$state.key` resolves from state
- `$module.output` resolves from previous module
- Nested paths work (e.g., `$state.user.address.city`)

### ✅ Workflow Execution Works
- JSON-driven workflow
- Steps execute in sequence
- Module pipeline within steps works

### ✅ JSON-Driven Composition Works
- No code changes needed to create workflows
- Pure configuration

## POC Modules

### user.text_input
**Purpose:** Get text input from user via terminal

**Inputs:**
- `prompt` (string, required): Prompt to display
- `default` (string, optional): Default value

**Outputs:**
- `value` (string): User's input

---

### prompt.template
**Purpose:** Build text from template with variable substitution

**Inputs:**
- `template` (string, required): Template with {variable} placeholders
- `variables` (object, optional): Variable name/value pairs

**Outputs:**
- `text` (string): Rendered template

---

### display.print_text
**Purpose:** Display text to console

**Inputs:**
- `text` (string, required): Text to display
- `prefix` (string, optional): Prefix before text
- `header` (string, optional): Header to display first

**Outputs:** (none - side-effect module)

---

### io.save_json
**Purpose:** Save data to JSON file

**Inputs:**
- `data` (object, required): Data to save
- `file_path` (string, required): Path to save file
- `indent` (number, optional): Indentation spaces (default: 2)

**Outputs:**
- `file_path` (string): Path where file was saved

## Next Steps

### For Full Implementation:

1. **More Modules**
   - API call module
   - User selection modules
   - Advanced display modules (tables, colors)
   - Conditional logic modules
   - Loop modules
   - Refinement workflow module

2. **Module Auto-Discovery**
   - Scan module directories
   - Auto-register on startup
   - Hot reload support

3. **Error Handling**
   - Better error messages
   - Retry policies
   - Checkpointing
   - Resume from failure

4. **Advanced Features**
   - Parallel module execution
   - Conditional steps
   - Looping constructs
   - Module versioning

5. **Testing**
   - Unit tests for each module
   - Integration tests for workflows
   - Validation of module contracts

## Architecture Benefits

### Compared to Current Refactored Code:

| Aspect | Current | POC Modular |
|--------|---------|-------------|
| Extensibility | Add new step class | Drop in module file |
| Composition | Fixed step sequence | JSON-defined pipeline |
| Reusability | Some core modules | Everything reusable |
| Testing | Test entire steps | Test individual modules |
| Configuration | workflow.json for data | workflow.json for logic |
| State | Distributed (user_inputs) | Centralized (StateManager) |
| Coupling | Steps import modules | Modules are independent |

### Key Improvements:

✅ **True Plug & Play** - Add modules without code changes
✅ **Pure Configuration** - Workflows are 100% JSON
✅ **Testable** - Modules tested in isolation
✅ **Composable** - Build complex workflows from simple parts
✅ **Stateless** - No hidden state, predictable behavior
✅ **Flexible** - Rearrange workflow by editing JSON

## Conclusion

This POC successfully demonstrates that the modular architecture is:
- **Feasible** - All core concepts work
- **Simple** - Clean, understandable code
- **Powerful** - Enables workflow composition
- **Extensible** - Easy to add new modules

The foundation is solid for building the full system!
