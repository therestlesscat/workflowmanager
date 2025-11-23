# Known Issues in Refactored Code

## Critical Issue: Step1 Incomplete

### Problem
Step1 refactoring is **incomplete**. It only handles 1 of 3 execution blocks.

### Execution Blocks in Step1
From workflow.json, Step1 has THREE execution blocks:

1. ✅ **user_input** - Collect tone_selection, theme_selection, clarifiers (IMPLEMENTED)
2. ❌ **prompt_execution** - Generate aesthetic concepts with API, display, and get user selection (MISSING!)
3. ❌ **prompt_execution** - Expand selected idea into scene summary with API (MISSING!)

### Current Code
```python
# d:\openai\refactor\steps\step1.py
def execute(self) -> bool:
    for execution in self.step_config['execution']:
        exec_type = execution.get('type')

        if exec_type == 'user_selection':  # Not in workflow.json for step1
            self._handle_user_selection(execution)
        elif exec_type == 'user_input':  # Only handles block 1
            self._handle_user_input(execution)
        # MISSING: handler for 'prompt_execution' type!

    # Tries to save output but selected_idea is missing
    step_output = self.construct_step_output()  # FAILS HERE!
    self.save_step_output(step_output, clear_cache=True)
    return True
```

### What's Missing
Step1 needs a `_handle_prompt_execution()` method that:

1. **For aesthetic concept generation (block 2):**
   - Build prompt from static_prompt + dynamic_prompt with user inputs
   - Call AI API to generate aesthetic_concepts
   - Display concepts in table format (already have `_display_aesthetic_concept`)
   - Get user selection (already have `_select_aesthetic_concept_and_idea`)
   - Store selected concept/idea in `user_inputs['selected_idea']`
   - Support rerun with feedback

2. **For scene summary expansion (block 3):**
   - Build prompt from static_prompt + dynamic_prompt with selected idea
   - Call AI API to generate scene_summary
   - Store scene_summary in `user_inputs['scene_summary']`

### Why This Wasn't Caught
1. **Unit tests** - Tested individual methods but didn't test full Step1 execution
2. **Integration tests** - Created after the fact, would have caught this but weren't run during refactoring

### Impact
- Step1 cannot complete execution
- Output contract validation fails: "Missing required field: user_inputs"
- Workflow cannot proceed past Step1

### Workaround
**Use the original script** (`workflow_processor.py`) until Step1 is fully refactored:
```bash
python workflow_processor.py --workflow_template workflow.json --project_folder ./project
```

### Fix Required
Add prompt_execution handling to Step1:

```python
# Pseudo-code for what needs to be added

def execute(self) -> bool:
    for execution in self.step_config['execution']:
        exec_type = execution.get('type')

        if exec_type == 'user_input':
            self._handle_user_input(execution)

        elif exec_type == 'prompt_execution':  # ADD THIS
            self._handle_prompt_execution(execution)

    # Now all data should be populated
    step_output = self.construct_step_output()
    self.save_step_output(step_output, clear_cache=True)
    return True

def _handle_prompt_execution(self, execution: Dict) -> None:
    """Handle API-based prompt execution."""
    # Build prompt (use PromptEngine)
    # Call API (use ai_provider)
    # Parse response
    # If selection_required, display and get user selection
    # Store results in user_inputs
```

### Similar Issues May Exist In
- Step2, Step3, Step4, Step5, Step6, Step7, Step8
- Any step with prompt_execution blocks

### Root Cause
The refactoring focused on extracting core modules (PromptEngine, APIExecutor, etc.) but didn't fully implement all execution types in each step. Steps were only partially refactored.

### Lesson Learned
When refactoring:
1. ✅ Extract reusable modules (done)
2. ✅ Write unit tests for modules (done)
3. ❌ **Verify each step handles ALL execution types** (not done)
4. ❌ **Write integration tests BEFORE refactoring** (done too late)
5. ❌ **Test full workflow execution** (not done until user tested)

### Recommendation
**Complete the refactoring properly OR revert to original script.**

Partial refactoring is worse than no refactoring because:
- Code looks organized but doesn't work
- Users expect refactored code to work
- Debugging is harder (which code path is broken?)

## Status Update

**As of latest commit:**
- **Step1**: ✅ COMPLETE - All 3 execution blocks implemented
  - User input collection ✅
  - Aesthetic concept generation ✅
  - Scene summary generation ✅
- **Step2-8**: ⚠️ Need verification (may have similar issues)

## Testing Required

Before considering refactored code production-ready:
1. ✅ Test Step1 end-to-end (ready to test)
2. ⚠️ Test Step2-8 for prompt_execution handling
3. ⚠️ Add integration tests with real workflow.json
4. ⚠️ Test full workflow execution (Step1 → Step8)

## Current Recommendation

**Test the refactored code now.** Step1 is complete and should work. If you encounter issues:
- Report them
- Fall back to original script if needed
- We'll fix issues as they arise

## Next Steps
1. Test Step1 with real workflow
2. Verify Step2-8 execution blocks
3. Complete any missing implementations
4. Add integration tests for each step
5. Full workflow testing
