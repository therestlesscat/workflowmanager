# Workflow Processor - Session Context

**Last Updated:** 2025-01-09
**Project:** Dynamic Multi-Step Workflow Processor with AI Integration
**Status:** Step 2 implementation in progress

---

## 🎯 Project Overview

A Python-based workflow processor that executes multi-step creative workflows defined in JSON templates. Integrates with OpenAI GPT-5 API to generate content at each step, with support for user inputs, cross-step references, and automatic resumption.

**Key Features:**
- Dynamic workflow execution from JSON templates
- User input collection with multi-select support
- AI-powered content generation via OpenAI API
- Cross-step data references using `$ref` syntax
- Automatic step skipping (resume from any point)
- Rerun capability with variation strategies
- Explicit output mapping (no hardcoded fields)

---

## 📁 File Structure

```
d:\openai\
├── workflow_processor.py          # Main processor (850+ lines)
├── workflow.json                   # Workflow template (step 1 & 2)
├── OPENAI_API_KEY.txt             # API key (not in repo)
├── SESSION_CONTEXT.md             # This file
└── output/                        # Generated outputs
    ├── workflow_state.json        # Global variables (duration)
    ├── step_step1_output.json     # Step 1 results
    └── step_step2_output.json     # Step 2 results (when complete)
```

---

## 🏗️ Architecture & Design Decisions

### **1. Step Execution Flow**
```
Check if output file exists → Skip step if yes
                           ↓
Load workflow state (duration, etc.)
                           ↓
Execute user_input steps → Store in user_inputs
                           ↓
Execute prompt_execution steps → Call OpenAI API
                           ↓
Map response to output_contract → Save JSON file
```

### **2. Cross-Step References**
Uses `$ref` syntax to reference previous step outputs:
```json
{
  "$ref": {
    "step": "step1",
    "path": "final_output.scene_summary.visual_scene_plan.environment_type"
  }
}
```

**Implementation:**
- `_load_step_output()` - Loads previous step JSON files (cached)
- `_resolve_reference()` - Resolves $ref to actual values
- `_get_nested_value()` - Navigates nested paths with array indexing

### **3. Output Mapping System**
No field names hardcoded in Python! Uses explicit mapping in workflow.json:
```json
{
  "output_mapping": {
    "user_inputs.tone_selection": "user_selected_tone_selection",
    "scene_summary": "scene_summary"
  },
  "output_contract": { /* JSON schema */ }
}
```

### **4. Rerun with Variations (Step 1 - Concepts)**
When user types 'r' at selection prompt:
- Stores previous result titles
- Adds variation instructions to prompt
- Optional feedback prompt
- Generates fresh results avoiding duplicates

### **5. Selective Prompt Refinement (Step 2 - Model Prompts)**
Iterative refinement loop after prompts are generated:
1. Display all 6 model prompts
2. Ask: "Would you like to refine any prompts? (y/n)"
3. If yes:
   - Show numbered list of models (1-6)
   - User selects: "1,3,5" (comma-separated, multi-select)
   - User provides specific feedback: "Add warmer lighting emphasis"
   - AI refines ONLY selected prompts (incremental changes)
   - Merge refined prompts back with unchanged ones
   - Display updated prompts
   - Loop back to step 2
4. If no: Save final prompts and continue

**Key Points:**
- Only selected prompts are regenerated (saves API cost)
- Incremental changes (not brand new prompts)
- Maintains format and structure of original
- Can refine multiple times until satisfied

---

## 🔧 Recent Changes & Implementations

### **Session 1: Core Infrastructure**
- ✅ Basic workflow processor with step execution
- ✅ User input collection with multi-select
- ✅ OpenAI API integration (GPT-5)
- ✅ JSON parsing with error handling

### **Session 2: Selection & Display**
- ✅ Fixed selection prompt not appearing (was hidden in nested conditionals)
- ✅ Refactored `_process_prompt_execution_step()` from 300 lines to clean, linear flow
- ✅ Removed obsolete methods: `_find_next_prompt_execution`, `_extract_structured_data`, `_flatten_dict`, `_ensure_selected_idea`
- ✅ Added explicit `selection_required: true` flag in workflow.json
- ✅ Changed table display to card-style format (better for long text)

### **Session 3: Rerun Feature**
- ✅ Added rerun option at selection prompt ('r' or 'rerun')
- ✅ Variation prompt with previous results tracking
- ✅ Optional feedback support via `rerun_feedback_prompt` field
- ✅ Removed temperature parameter (not supported in GPT-5)

### **Session 4: Output System**
- ✅ Added `output_mapping` - explicit field mapping in JSON
- ✅ Helper methods: `_get_nested_value()`, `_set_nested_value()`
- ✅ Output wrapped in `final_output` to match contract structure
- ✅ Validation against `output_contract` schema

### **Session 5: Step 2 & Cross-References**
- ✅ Array indexing support: `animation_plan[0].element`
- ✅ `$ref` resolution for cross-step data
- ✅ Step output caching to avoid repeated file reads
- ✅ UTF-8 encoding for all file operations
- ✅ Workflow state file for global variables (duration)
- ✅ Automatic step skipping when output exists
- ✅ Nested placeholder formatting: `{visual_scene_plan.environment_type}`
- ✅ Formatted prompt display for step 2 (readable, copyable with proper newlines)
- ✅ Selective prompt refinement - Multi-select specific prompts, provide targeted feedback, make incremental changes
- ✅ `--ask-for-refinement` flag - Optional refinement prompt (only when flag is passed, not default behavior)
- ✅ Immediate output saving - Prompts saved immediately after generation and after each refinement (safe to cancel)
- ✅ Resume refinement - When output exists and `--ask-for-refinement` is passed, load existing prompts and allow further refinement

### **Session 6: Per-Model Prompt Restructure**
- ✅ Restructured workflow.json step 2 - Separate static_prompt and dynamic_prompt for each model (SORA_2_A, SORA_1_A, PHOENIX_1_0_A, LEONARDO_ANIME_XL_A, MIDJOURNEY_A, MIDJOURNEY_B)
- ✅ Per-model initial generation - `_construct_per_model_prompt()` compiles all 6 model prompts with their specific rules and scene context
- ✅ Context-based refinement - Removed all hardcoded compression strategies and instructions
- ✅ Full context refinement - `_construct_refinement_prompt()` provides: (1) original model-specific generation rules, (2) original scene context with resolved values, (3) current prompt, (4) user's change request
- ✅ Metadata storage - Per-model metadata stored during generation and reconstructed during resume
- ✅ Comprehensive API logging - `--verbose` flag shows full request/response to OpenAI including all messages

### **Session 7: JSON Structured Requests with Schemas**
- ✅ JSON structured initial generation - Request sent as JSON object with clear field definitions (task, instruction, scene_context, models array with generation_rules and scene_application_instruction)
- ✅ JSON structured refinement - Request sent as JSON object (task, instruction, user_change_request, models_to_refine with original_generation_rules, original_scene_context, current_prompt, current_length)
- ✅ Response format schemas - Added OpenAI Structured Outputs with strict JSON schemas defining expected response structure
- ✅ Updated system messages - Clear instructions to parse JSON requests and respond with JSON objects
- ✅ Schema validation - OpenAI enforces schema compliance ensuring all required fields present with correct types
- ✅ Enhanced debug logging - Shows response_format schema when --verbose enabled
- ✅ Character count in titles - All prompt displays show character count (e.g., "SORA 2 — A (Cinematic) (1250 characters)")
- ✅ Selective refinement display - After refinement, only refined prompts are shown (not all 6), while all prompts remain in memory for next refinement

### **Session 8: Platform-Agnostic AI Provider Abstraction**
- ✅ AIProvider abstract base class - Defines common interface for all AI providers (call_api, get_provider_name, _load_api_key)
- ✅ OpenAIProvider implementation - Handles OpenAI API (GPT-5, GPT-4, etc.) with structured outputs support
- ✅ ClaudeProvider implementation - Handles Anthropic Claude API (Sonnet 4.5, Opus 4, etc.) with message format conversion
- ✅ ai_config.json - Separate configuration file for AI provider settings (provider, model, api_key_file, max_completion_tokens)
- ✅ Provider-specific logging - Each provider logs requests/responses in its own format
- ✅ Easy provider switching - Change ai_config.json to switch between OpenAI and Claude
- ✅ Example configs - ai_config.openai.example.json and ai_config.claude.example.json for reference

### **Session 9: OpenAI Responses API Support**
- ✅ Dual API support - OpenAIProvider now supports both Chat Completions (/v1/chat/completions) and Responses API (/v1/responses)
- ✅ use_responses_api flag - Configurable in ai_config.json to switch between APIs
- ✅ Automatic format conversion - Converts request format (messages → input, response_format → text.format)
- ✅ Response parsing - Handles Responses API output structure (output[0].content[0].text)
- ✅ Provider name indication - Shows which API is active ("OpenAI (Chat Completions)" or "OpenAI (Responses API)")
- ✅ API-specific logging - Logs show which endpoint is being used with full request/response details

---

## 📝 Current Workflow Steps

### **Step 1: Scene Ideation**
**Executions:**
1. User input - Tone, Theme, Clarifiers
2. Prompt execution (with `selection_required: true`) - Generate 5 concepts with 3 ideas each
3. Prompt execution - Expand selected idea into scene summary

**Output:** User inputs, selected idea, scene summary with visual_scene_plan and animation_plan

**Status:** ✅ Complete and tested

### **Step 2: Text → Image Prompts**
**Executions:**
1. Prompt execution - Generate model-specific prompts for 6 AI models

**Input:** References step 1 output via `$ref` (scene_summary fields)

**Output:** 6 model-optimized prompts (SORA 2, SORA 1, PHOENIX, LEONARDO, MIDJOURNEY A&B)

**Status:** 🔄 Recently implemented, testing in progress

---

## 🔍 Key Implementation Details

### **Path Navigation with Array Indexing**
```python
# Handles: "animation_plan[0].element"
def _get_nested_value(self, data: dict, path: str):
    # Splits on dots, detects [0] patterns
    # Returns: data['animation_plan'][0]['element']
```

### **Template Placeholder Formatting**
```python
# Handles: {visual_scene_plan.environment_type}
def _format_template_with_values(self, template: str, values: dict):
    # Direct string replacement (not Python format())
    # Works with any nested path format
```

### **Step Skipping Logic**
```python
if os.path.exists(output_file):
    # Load into cache for later steps
    # Display skip message
    # Continue to next step
```

---

## 🐛 Known Issues & Solutions

### **Issue:** Unicode decode error on Windows
**Solution:** Added `encoding='utf-8'` to all file operations + `ensure_ascii=False` for JSON output

### **Issue:** Selection prompt not appearing
**Root Cause:** Complex nested conditionals with early returns
**Solution:** Refactored to linear flow with explicit `selection_required` flag

### **Issue:** Nested placeholders causing KeyError
**Root Cause:** Python's `.format()` doesn't support `{a.b.c}` syntax
**Solution:** Custom `_format_template_with_values()` using string replacement

### **Issue:** Duration asked on every run
**Root Cause:** Global workflow variables not persisted
**Solution:** Added `workflow_state.json` to store duration

---

## 🎨 Display Format

### **Concept Cards (not tables):**
```
================================================================================
 AESTHETIC CONCEPTS
================================================================================

┌─ CONCEPT 1: Serene Morning Light
│
│  Description: Soft golden rays filtering through morning mist...
│  Emotional Tone: Peaceful awakening, gentle optimism
│
│  ┌─ [1.1] Sunrise Over Still Water
│  │
│  │  Visual: A calm lake reflecting the early morning sky...
│  │  Emotion: Tranquil hope and fresh beginnings
│  │  Camera: Wide establishing shot, low angle
│  │  Lighting: Warm golden hour, soft diffused light
│  │  Motion: Gentle ripples on water surface
│  │  Loopable: Yes
│  │
│  └─
```

---

## 🚀 Next Steps / TODO

1. **Test step 2 execution** - Verify $ref resolution and prompt generation
2. **Validate output** - Check all 6 model prompts against validation rules
3. **Add step 3** (if needed) - Further processing or final output
4. **Error handling** - Graceful handling of missing references
5. **Documentation** - User guide for workflow.json structure

---

## 💡 Usage Examples

### **Run entire workflow:**
```bash
python workflow_processor.py --workflow_template workflow.json --project_folder output
```

### **Reset and re-run step 1:**
```bash
del output\step_step1_output.json
python workflow_processor.py --workflow_template workflow.json --project_folder output
```

### **Reset everything:**
```bash
del output\*.json
python workflow_processor.py --workflow_template workflow.json --project_folder output
```

### **Enable verbose logging:**
```bash
python workflow_processor.py --workflow_template workflow.json --project_folder output --verbose
```

### **Enable prompt refinement for step 2:**
```bash
python workflow_processor.py --workflow_template workflow.json --project_folder output --ask-for-refinement
```

### **Resume refinement of existing prompts:**
```bash
# If step 2 output already exists, this will load it and allow further refinement
python workflow_processor.py --workflow_template workflow.json --project_folder output --ask-for-refinement
```

### **Switch AI provider (OpenAI vs Claude):**
```bash
# Edit ai_config.json to switch providers

# For OpenAI GPT-5 with Chat Completions:
{
  "provider": "openai",
  "model": "gpt-5",
  "api_key_file": "OPENAI_API_KEY.txt",
  "max_completion_tokens": 100000,
  "use_responses_api": false
}

# For OpenAI with Responses API (newer, stateful):
{
  "provider": "openai",
  "model": "gpt-4o",
  "api_key_file": "OPENAI_API_KEY.txt",
  "max_completion_tokens": 100000,
  "use_responses_api": true
}

# For Claude Sonnet 4.5:
{
  "provider": "claude",
  "model": "claude-sonnet-4-5-20250929",
  "api_key_file": "CLAUDE_API_KEY.txt",
  "max_completion_tokens": 100000
}
```

---

## 🔑 Key Classes & Methods

### **AIProvider (Abstract Base Class)**
- `call_api()` - Make API call and return response content (abstract method)
- `get_provider_name()` - Get the provider name (abstract method)
- `_load_api_key()` - Load API key from file (abstract method)

### **OpenAIProvider**
- `call_api()` - Routes to either Chat Completions or Responses API based on config
- `_call_chat_completions_api()` - Makes request to /v1/chat/completions (default)
- `_call_responses_api()` - Makes request to /v1/responses (stateful, newer API)
- `_log_request()` - Logs request details with model, tokens, schema, API type
- `_log_response()` - Logs full API response with API type indicator

### **ClaudeProvider**
- `call_api()` - Makes Anthropic Claude API request, converts message format
- `_log_request()` - Logs request details (notes that strict schemas not supported)
- `_log_response()` - Logs full API response

### **WorkflowProcessor**
- `__init__()` - Load workflow, setup logging, accept ask_for_refinement flag
- `process_workflow()` - Main entry point, iterates through steps, handles resume refinement
- `_process_user_input_step()` - Collect user selections
- `_process_prompt_execution_step()` - Call API, handle responses, get selections, trigger refinement if enabled
- `_construct_prompt()` - Build prompt from template + data (detects per-model vs legacy structure)
- `_construct_per_model_prompt()` - Build combined prompt for all 6 models with their specific rules and scene context
- `_construct_refinement_prompt()` - Build refinement prompt with full original context (no hardcoded instructions)
- `_refine_prompts()` - Call API to refine selected prompts, validate response
- `_select_prompts_to_refine()` - Multi-select UI for choosing which prompts to refine
- `_construct_step_output()` - Map data to output_contract
- `_load_step_output()` - Load previous step JSON (cached)
- `_resolve_reference()` - Resolve $ref to actual values
- `_get_nested_value()` - Navigate paths like `a.b[0].c`
- `_format_template_with_values()` - Replace placeholders
- `_call_openai_api()` - Make API call with debug logging (request/response when --verbose enabled)

---

## 📊 Data Flow Example

**Step 1 Output:**
```json
{
  "final_output": {
    "user_inputs": { "tone_selection": ["Peaceful"], ... },
    "selected_idea": { "title": "Sunrise Over Still Water", ... },
    "scene_summary": {
      "visual_scene_plan": { "environment_type": "lakeside dawn", ... },
      "animation_plan": [
        { "layer": 1, "element": "water ripples", "motion": "gentle wave", ... }
      ]
    }
  }
}
```

**Step 2 References:**
```json
{
  "dynamic_input": {
    "visual_scene_plan.environment_type": {
      "$ref": {
        "step": "step1",
        "path": "final_output.scene_summary.visual_scene_plan.environment_type"
      }
    }
  }
}
```

**Resolution:**
```
$ref → Loads step_step1_output.json
    → Navigates: final_output.scene_summary.visual_scene_plan.environment_type
    → Returns: "lakeside dawn"
    → Prompt gets: {visual_scene_plan.environment_type} → "lakeside dawn"
```

---

## 🤝 For New Session

**Quick Start:**
1. Read this file (`SESSION_CONTEXT.md`)
2. Check `output/` folder for existing step outputs
3. Review last "Recent Changes" section above
4. Ask me about current issue or next task

**Common Commands:**
- "Read workflow_processor.py and help me debug [issue]"
- "Show me the step 2 definition in workflow.json"
- "What's the current state of the workflow?"

---

## 📝 Notes & Observations

- GPT-5 only supports temperature=1 (default), no custom values
- Card-style display works better than tables for long descriptions
- Step outputs must have `final_output` wrapper to match $ref paths
- Workflow state file is key for resumable workflows
- Explicit mapping beats heuristic field matching every time

---

**End of Session Context**
