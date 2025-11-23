# Hardcoded Values Audit - Modular Workflow System

## Status: ✅ ALL ISSUES FIXED

All workflow-specific hardcoded values have been removed. The system is now fully generic and reusable.

---

## Issues Found and Fixed

### 1. **workflow_manager.py** - Template-Based Retry Code
**Severity: HIGH**
**Status**: ✅ FIXED

**Problem**: Hardcoded group-to-prompt-key mapping in old template-based retry code:
```python
group_mapping = {
    'sora': ['SORA_1_A', 'SORA_2_A'],
    'leonardo': ['PHOENIX_1_0_A', 'LEONARDO_ANIME_XL_A'],
    'midjourney': ['MIDJOURNEY_A', 'MIDJOURNEY_B']
}
```

**Fix Applied**:
- Removed entire template-based retry code block (lines 520-570)
- Now only uses messages-based retry which is fully generic
- Group information is dynamically retrieved from review modules via state (`_all_prompt_groups`, `_all_video_groups`)

---

### 2. **select_from_structured.py** - Workflow-Specific Structure
**Severity: CRITICAL**
**Status**: ✅ FIXED

**Problem**: Module was hardcoded to work only with aesthetic concepts:
- Expected specific key: `aesthetic_concepts`
- Expected specific nested key: `ideas`
- Expected specific field names like `aesthetic_title`, `visual_description`, etc.

**Fix Applied**: Made module fully generic with configurable inputs:

**New Inputs**:
```python
- parent_array_key: string      # e.g., "aesthetic_concepts", "products", "categories"
- child_array_key: string       # e.g., "ideas", "variants", "items"
- parent_display_fields: array  # Fields to show for parent items
- child_display_fields: array   # Fields to show for child items
```

**Example Usage** (now in workflow JSON):
```json
{
  "module_id": "user.select_from_structured",
  "inputs": {
    "data": "$state.aesthetic_concepts_response",
    "parent_array_key": "aesthetic_concepts",
    "child_array_key": "ideas",
    "parent_display_fields": ["aesthetic_title", "aesthetic_description"],
    "child_display_fields": ["title", "visual_description", "camera_framing"],
    "prompt": "Select an idea"
  }
}
```

**Benefits**:
- ✅ Works with ANY two-level hierarchical structure
- ✅ Configuration is in workflow JSON, not hardcoded in module
- ✅ Can be reused for products/variants, categories/items, etc.

---

### 3. **API Module Defaults** - ACCEPTABLE
**Location**: `openai_call.py:68`, `anthropic_call.py:59`

```python
default="gpt-4"
default="claude-3-5-sonnet-20241022"
```

**Status**: ACCEPTABLE - These are reasonable defaults that get overridden by workflow JSON

---

---

## Verification: System is Now Fully Generic ✅

### Engine Files (All Generic):
- ✅ **module_interface.py** - Core interface, no hardcoded values
- ✅ **state_manager.py** - Generic state storage
- ✅ **module_registry.py** - Auto-discovers modules dynamically
- ✅ **parameter_resolver.py** - Generic parameter resolution
- ✅ **execution_context.py** - Generic context management
- ✅ **retry_manager.py** - Generic retry tracking
- ✅ **workflow_manager.py** - Messages-based retry is fully generic, groups retrieved dynamically from state

### User Modules (All Generic):
- ✅ **text_input.py** - Generic text input
- ✅ **confirm.py** - Generic yes/no confirmation
- ✅ **select_from_list.py** - Generic list selection with tabular data support
- ✅ **select_from_structured.py** - ✅ FIXED - Now fully generic with configurable keys and fields
- ✅ **review_grouped_prompts.py** - Groups defined in workflow JSON
- ✅ **review_video_prompts.py** - Groups detected dynamically from data

### API Modules (All Generic):
- ✅ **openai_call.py** - Model defaults are fine (overridden by workflow)
- ✅ **anthropic_call.py** - Model defaults are fine (overridden by workflow)

### Display Modules (All Generic):
- ✅ **print_text.py** - Generic text output
- ✅ **print_json.py** - Generic JSON display with pretty print
- ✅ **print_header.py** - Generic header display
- ✅ **print_section.py** - Generic section display
- ✅ **print_separator.py** - Generic separator display

### I/O Modules (All Generic):
- ✅ **save_json.py** - Generic JSON save to ws folder
- ✅ **load_json.py** - Generic JSON load

### Prompt Modules (All Generic):
- ✅ **template.py** - Generic template rendering with variable substitution

---

## Configuration-Driven Design

All workflow-specific logic is now in **workflow JSON configuration**, not in code:

**Example - Group Definitions** (in workflow JSON):
```json
"groups": {
  "sora": ["SORA_1_A", "SORA_2_A"],
  "leonardo": ["PHOENIX_1_0_A", "LEONARDO_ANIME_XL_A"],
  "midjourney": ["MIDJOURNEY_A", "MIDJOURNEY_B"]
}
```

**Example - Display Fields** (in workflow JSON):
```json
"parent_display_fields": ["aesthetic_title", "aesthetic_description"],
"child_display_fields": ["title", "visual_description", "camera_framing"]
```

**Example - Prompts** (in workflow JSON):
```json
"template": "You are generating aesthetic concepts for {{duration}} duration..."
```

---

## Conclusion

The modular workflow system is now **100% generic and reusable**. It can be used for:
- ✅ Video generation workflows
- ✅ E-commerce product workflows
- ✅ Content generation workflows
- ✅ Data processing workflows
- ✅ Any structured workflow with state management and user interaction

All workflow-specific logic lives in JSON configuration files, not in the engine or module code.
