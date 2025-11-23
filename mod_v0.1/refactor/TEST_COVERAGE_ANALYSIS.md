# Test Coverage Analysis - Complex Placeholder Bug

## What Went Wrong

The recent production bugs involving dotted and bracketed placeholders (`{visual_scene_plan.environment_type}` and `{animation_plan[0].element}`) were not caught by our test suite.

### Root Causes

1. **Unit Tests Used Simple Placeholders Only**
   - Tests only used simple names like `{aesthetic_title}`
   - Never tested dots: `{key.with.dots}`
   - Never tested brackets: `{key[0].element}`
   - Never tested combination: `{key[0].with.dots}`

2. **Integration Tests Only Covered Step 1**
   - Step 1 is user input only, doesn't use PromptEngine formatting
   - Step 2 (which uses complex multi-model structure) was never tested
   - Step 3 (which uses multi-prompt structure) was never tested

3. **No Tests Against Real workflow.json Patterns**
   - Tests used simplified, mocked configurations
   - Real workflow.json has complex nested structures
   - Never validated against actual production data patterns

## The Bug

Python's `.format()` method cannot handle:
- Dots in placeholder names (treats as attribute access)
- Brackets in placeholder names (treats as indexing)

```python
# This fails:
template = "Value: {animation_plan[0].element}"
data = {"animation_plan[0].element": "Primary Light"}
result = template.format(**data)  # KeyError!

# Python tries to:
# 1. Look up 'animation_plan' in data
# 2. Index it with [0]
# 3. Access .element attribute
# But we have "animation_plan[0].element" as a single string key!
```

## The Fix

Convert both keys and template placeholders to safe format:
```python
# Convert: animation_plan[0].element -> animation_plan_0_element
safe_key = key.replace('[', '_').replace(']', '').replace('.', '_')
```

Applied in all three prompt building methods:
- `_build_single_model_prompt()` - Steps 1, 4, 5, 6
- `_build_multi_model_prompt()` - Step 2
- `_build_multi_prompt_structure()` - Step 3

## Test Improvements

### 1. Enhanced Unit Tests (`test_prompt_engine.py`)

Added comprehensive tests covering:

**Test: `test_build_prompt_with_dotted_placeholders`**
```python
# Tests placeholders like {visual_scene_plan.environment_type}
execution = {
    'prompt_structure': {
        'dynamic_prompt': 'Environment: {visual_scene_plan.environment_type}'
    },
    'dynamic_input': {
        'visual_scene_plan.environment_type': 'Forest clearing'
    }
}
```

**Test: `test_build_prompt_with_bracket_placeholders`**
```python
# Tests placeholders like {animation_plan[0].element}
execution = {
    'prompt_structure': {
        'dynamic_prompt': 'Layer: {animation_plan[0].element} - {animation_plan[0].motion}'
    },
    'dynamic_input': {
        'animation_plan[0].element': 'Primary Light',
        'animation_plan[0].motion': 'Gentle fade'
    }
}
```

**Test: `test_build_prompt_multi_model_structure`**
```python
# Tests Step 2's multi-model structure with complex placeholders
execution = {
    'prompt_structure': {
        'global_context': 'GLOBAL RULES',
        'models': {
            'SORA_2_A': {
                'dynamic_prompt': 'Environment: {visual_scene_plan.environment_type}\nMotion: {animation_plan[0].motion}'
            }
        }
    }
}
```

**Test: `test_build_prompt_multi_prompt_structure`**
```python
# Tests Step 3's multi-prompt structure (motion_2_0, midjourney_animate)
execution = {
    'prompt_structure': {
        'motion_2_0': {
            'dynamic_prompt': 'Scene: {visual_scene_plan.environment_type}'
        },
        'midjourney_animate': {
            'dynamic_prompt': 'Motion: {animation_plan[0].motion}'
        }
    }
}
```

### 2. New Integration Tests (`test_integration_workflow.py`)

Added `TestStep2Integration` class with:

**Test: `test_step2_prompt_building_with_complex_placeholders`**
- Uses real Step 2 configuration structure from workflow.json
- Tests ReferenceResolver + PromptEngine integration
- Validates all resolved values appear in final prompt
- Verifies multi-model sections (SORA_2_A, MIDJOURNEY_A) render correctly

**Test: `test_step2_handles_all_animation_layers`**
- Tests all 4 animation plan layers: [0], [1], [2], [3]
- Ensures bracket notation works for all array indices
- Validates complete animation plan data flow

## How to Run Tests

### Run All New Placeholder Tests
```bash
cd d:\openai\refactor
pytest tests/test_prompt_engine.py::TestPromptEngine::test_build_prompt_with_dotted_placeholders -v
pytest tests/test_prompt_engine.py::TestPromptEngine::test_build_prompt_with_bracket_placeholders -v
pytest tests/test_prompt_engine.py::TestPromptEngine::test_build_prompt_multi_model_structure -v
pytest tests/test_prompt_engine.py::TestPromptEngine::test_build_prompt_multi_prompt_structure -v
```

### Run Step 2 Integration Tests
```bash
pytest tests/test_integration_workflow.py::TestStep2Integration -v
```

### Run Full Test Suite
```bash
pytest tests/ -v
```

## Testing Best Practices Going Forward

### 1. **Test with Real Data Patterns**
- Use actual workflow.json structures in tests
- Don't simplify complex nested configurations
- Validate against production data shapes

### 2. **Test All Structural Variants**
- Single-model structure (Steps 1, 4, 5, 6)
- Multi-model structure (Step 2)
- Multi-prompt structure (Step 3)

### 3. **Test Complex Placeholder Patterns**
Always test these placeholder variations:
- Simple: `{title}`
- Dotted: `{visual_scene_plan.environment_type}`
- Bracketed: `{animation_plan[0].element}`
- Combined: `{animation_plan[0].motion.speed}`

### 4. **Integration Tests Should Cover All Steps**
Current coverage:
- ✅ Step 1 - User Input
- ✅ Step 2 - Image Prompt Generation (NEW)
- ❌ Step 3 - Animation Prompt Generation (TODO)
- ❌ Step 4 - Text Paragraph Generation (TODO)
- ❌ Step 5 - Audio Generation (TODO)
- ❌ Step 6 - Composition Instructions (TODO)
- ❌ Step 7 - Theme & Color Selection (TODO)
- ❌ Step 8 - Workflow Summary Export (TODO)

### 5. **Add Regression Tests for Each Bug**
When a bug is found in production:
1. Write a failing test that reproduces the bug
2. Fix the bug
3. Verify the test passes
4. Keep the test to prevent regression

## Test Naming Convention

Use descriptive names that explain what's being tested:
- ✅ `test_build_prompt_with_dotted_placeholders`
- ✅ `test_step2_handles_all_animation_layers`
- ❌ `test_prompt_1`
- ❌ `test_step2`

## Coverage Goals

Target coverage metrics:
- **Unit Tests**: 90%+ code coverage for core modules
- **Integration Tests**: All 8 workflow steps covered
- **Edge Cases**: All known placeholder patterns tested
- **Regression**: All production bugs have corresponding tests

## Next Steps

1. **Install pytest if not present**:
   ```bash
   pip install pytest pytest-cov
   ```

2. **Run existing tests to verify they pass**:
   ```bash
   pytest tests/ -v
   ```

3. **Add integration tests for Steps 3-8**:
   - Step 3: Multi-prompt structure with motion_2_0, midjourney_animate
   - Step 4: Text generation with rerun functionality
   - Step 5: Audio generation
   - Step 6: Composition instructions with refinement
   - Step 7: Theme/color selection with image analysis
   - Step 8: File export functionality

4. **Set up CI/CD to run tests automatically**:
   - Run tests on every commit
   - Block merges if tests fail
   - Track coverage trends over time

## Conclusion

The placeholder formatting bugs were missed because:
1. Tests didn't match production complexity
2. Integration coverage was limited to Step 1
3. No validation against real workflow.json patterns

The new tests comprehensively cover:
- ✅ Dotted placeholders
- ✅ Bracketed placeholders
- ✅ Multi-model structures
- ✅ Multi-prompt structures
- ✅ Step 2 integration with real patterns

This ensures these bugs can't happen again and provides a template for testing the remaining steps.
