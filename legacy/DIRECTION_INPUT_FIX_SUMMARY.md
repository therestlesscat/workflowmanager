# Direction Input Feature - Conditional Rendering Fix

## Problem
The initial implementation used Mustache conditional syntax (`{{#user_direction}}...{{/user_direction}}`), but the template engine (`prompt.template` module) only supports simple variable substitution (`{{variable}}`), not conditional blocks.

When user skipped the direction input (empty value), the literal conditional syntax was appearing in API requests instead of being processed.

## Solution
Created a new `transform.conditional_text` module that handles conditional logic before template rendering.

### 1. New Module: `transform.conditional_text`

**Location:**
- `modular/modules/transform/conditional_text.py`
- `modular_dev/modules/transform/conditional_text.py`

**Functionality:**
- Checks if `condition_value` is empty (None, '', or whitespace-only)
- Returns `text_if_not_empty` when value exists
- Returns `text_if_empty` (default: "") when value is empty
- Replaces `$state.condition_value` placeholder with actual value

**Registration:**
- Added to `modular/modules/transform/__init__.py`
- Added to `modular_dev/modules/transform/__init__.py`

### 2. Workflow Changes

**Both `modular` and `modular_dev` workflows updated:**

**After user direction input, added:**
```json
{
  "module_id": "transform.conditional_text",
  "inputs": {
    "condition_value": "$state.user_direction",
    "text_if_not_empty": "- User Direction: $state.condition_value\n  ⚠️ CRITICAL: This user-provided direction MUST be treated as a top priority consideration when generating aesthetics and ideas. Ensure all concepts strongly align with this guidance while still respecting the tone, theme, and clarifiers above.",
    "text_if_empty": ""
  },
  "outputs_to_state": {
    "result": "user_direction_section"
  }
}
```

**After idea selection, added:**
```json
{
  "module_id": "transform.conditional_text",
  "inputs": {
    "condition_value": "$state.user_direction",
    "text_if_not_empty": "- User Direction: $state.condition_value\n  ⚠️ CRITICAL: This user-provided direction MUST be considered as you expand the scene. Ensure the expansion aligns with this guidance while still preserving the original idea's integrity.",
    "text_if_empty": ""
  },
  "outputs_to_state": {
    "result": "user_direction_section_scene"
  }
}
```

**Template variable updates:**
- `aesthetic_concepts_prompt_template`: Changed from `user_direction` to `user_direction_section`
- `scene_expansion` template: Changed from `user_direction` to `user_direction_section`

### 3. Template Updates

**All templates changed from:**
```
{{#user_direction}}
- User Direction: {{user_direction}}
  ⚠️ CRITICAL: ...
{{/user_direction}}
```

**To:**
```
{{user_direction_section}}
```

**Files updated:**
- `modular/workflows/oms/prompts/aesthetic_concepts_generation.txt`
- `modular_dev/workflows/oms/prompts/aesthetic_concepts_generation.txt`
- `modular/workflows/oms/prompts/scene_expansion.txt`
- `modular_dev/workflows/oms/prompts/scene_expansion_user.txt`

## How It Works Now

### When user provides direction:
1. User input: "underwater with bioluminescence"
2. Stored in: `$state.user_direction`
3. `transform.conditional_text` generates:
   ```
   - User Direction: underwater with bioluminescence
     ⚠️ CRITICAL: This user-provided direction MUST be treated as a top priority consideration...
   ```
4. Stored in: `$state.user_direction_section`
5. Template renders with full direction text

### When user skips (presses Enter):
1. User input: "" (empty)
2. Stored in: `$state.user_direction`
3. `transform.conditional_text` generates: "" (empty string)
4. Stored in: `$state.user_direction_section`
5. Template renders with no direction section (clean)

## Testing

**Test script:** `test_conditional_text.py`

All tests passed:
- ✓ Non-empty value: Renders full text with value substituted
- ✓ Empty string: Returns empty string
- ✓ None value: Returns empty string
- ✓ Whitespace only: Returns empty string

## Files Modified

### New Files:
- `modular/modules/transform/conditional_text.py`
- `modular_dev/modules/transform/conditional_text.py`
- `test_conditional_text.py` (test script)
- `fix_user_direction_conditionals.py` (update script)

### Modified Files:
- `modular/modules/transform/__init__.py`
- `modular_dev/modules/transform/__init__.py`
- `modular/workflows/oms/workflow_v2.json`
- `modular_dev/workflows/oms/workflow_v2.json`
- `modular/workflows/oms/prompts/aesthetic_concepts_generation.txt`
- `modular_dev/workflows/oms/prompts/aesthetic_concepts_generation.txt`
- `modular/workflows/oms/prompts/scene_expansion.txt`
- `modular_dev/workflows/oms/prompts/scene_expansion_user.txt`

## Result

✓ Direction input feature now works correctly
✓ Empty values produce clean prompts (no conditional syntax in API requests)
✓ Non-empty values include full CRITICAL warning text
✓ Compatible with both modular and modular_dev (including prompt caching)
