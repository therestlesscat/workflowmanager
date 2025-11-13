# Testing Workflow - Mandatory Process

**CRITICAL**: All code changes MUST follow this testing workflow before user testing.

## Core Principle

**Test First, Ship Second** - No code change reaches the user without passing tests.

## Workflow for Every Code Change

### Step 1: Write Tests FIRST (Before Implementation)

Before changing any code, write tests that cover:

1. **Unit Tests** - Test individual functions/methods in isolation
2. **Integration Tests** - Test component interactions
3. **Regression Tests** - Test that the specific bug you're fixing stays fixed

**Example:**
```python
# If fixing: "Step3 looks for files in ws_folder instead of project_folder"
# Write regression test FIRST:
def test_step3_regression_ws_folder_not_used_for_file_lookup():
    """REGRESSION TEST: Ensure files are looked up in project_folder, not ws_folder."""
    # Test the fix BEFORE implementing it
    ...
```

### Step 2: Run Tests After Implementation

After making code changes, run ALL affected tests:

```bash
# Run specific test file
python -m pytest tests/test_integration_workflow.py -v

# Run specific test class
python -m pytest tests/test_integration_workflow.py::TestStep3Integration -v

# Run specific test
python -m pytest tests/test_integration_workflow.py::TestStep3Integration::test_step3_file_input_with_filename_only -v

# Run all tests
python -m pytest tests/ -v
```

### Step 3: Fix Failures Immediately

**NEVER commit code with failing tests** related to your changes.

If tests fail:
1. Fix the code OR
2. Fix the test (if test assumptions were wrong) OR
3. Update related tests (if you intentionally changed behavior)

### Step 4: Verify Test Coverage

Ensure your changes are covered:

```bash
# Check if new code paths have tests
python -m pytest tests/ -v --tb=short

# Look for your test names in output
# Example: test_step3_file_input_with_filename_only PASSED
```

## Test Categories

### Integration Tests (`tests/test_integration_workflow.py`)

**When to add:**
- Adding new step functionality
- Changing how steps interact
- Modifying data flow between components
- Fixing bugs in step execution

**Example tests added for Step3 file input bug:**
```python
class TestStep3Integration:
    def test_step3_file_input_with_filename_only():
        """Test file lookup in project_folder"""

    def test_step3_file_input_with_relative_path():
        """Test relative path resolution"""

    def test_step3_regression_ws_folder_not_used_for_file_lookup():
        """REGRESSION: Ensure bug doesn't come back"""
```

### Unit Tests (`tests/test_*.py`)

**When to add:**
- Adding new methods to core modules
- Changing validation logic
- Modifying data transformations

**Files:**
- `test_prompt_engine.py` - Prompt construction tests
- `test_api_executor.py` - API call tests
- `test_selection_helper.py` - User selection tests
- `test_display_formatter.py` - Output formatting tests
- `test_refinement_mixin.py` - Refinement workflow tests

### Chaos/Property Tests (`tests/test_chaos_*.py`)

**When to add:**
- Want to test with random/edge-case inputs
- Need to verify robustness
- Testing error handling

## Common Patterns

### Testing with Mock User Input

```python
with patch('builtins.input', side_effect=['value1', 'value2', '']):
    # Code that calls input() will get these values
    step.execute()
```

### Testing File Operations

```python
@pytest.fixture
def temp_project_with_image():
    """Create temporary test environment"""
    temp_dir = tempfile.mkdtemp()
    image_path = os.path.join(temp_dir, "test.png")
    with open(image_path, 'wb') as f:
        f.write(b'\x89PNG\r\n\x1a\n')
    yield temp_dir, image_path
    shutil.rmtree(temp_dir, ignore_errors=True)
```

### Testing BaseStep Subclasses

```python
def test_step_functionality():
    step = StepClass(
        step_id='step_id',
        step_config={...},
        workflow={...},
        user_inputs={...},
        step_outputs_cache={...},
        ws_folder=temp_dir,
        project_folder=temp_dir,  # Don't forget this!
        ai_provider=Mock(),
        logger=Mock()
    )
    assert step.execute() == True
```

## Checklist for Pull Requests / Changes

Before marking work as "ready for user testing":

- [ ] All new code has corresponding tests
- [ ] All existing tests still pass
- [ ] Regression test added for any bug fix
- [ ] Integration test added for new features
- [ ] Ran full test suite: `python -m pytest tests/ -v`
- [ ] No test failures related to my changes
- [ ] Updated test documentation if needed

## What NOT to Do

❌ **Don't skip tests** - "I'll add tests later" never happens
❌ **Don't commit failing tests** - Fix them first
❌ **Don't disable tests** - Fix the code or the test properly
❌ **Don't test only happy path** - Test error cases too
❌ **Don't rely solely on manual testing** - Automated tests catch regressions

## Benefits of This Workflow

✅ Catch bugs before user testing
✅ Prevent regressions
✅ Document expected behavior
✅ Enable confident refactoring
✅ Reduce back-and-forth with user
✅ Save time in the long run

## Example: Step3 File Input Bug Fix

**What we did RIGHT:**

1. **Identified the bug**: Files looked up in ws_folder instead of project_folder
2. **Wrote tests FIRST** (6 comprehensive tests):
   - `test_step3_file_input_with_filename_only`
   - `test_step3_file_input_with_relative_path`
   - `test_step3_file_input_with_absolute_path`
   - `test_step3_rejects_nonexistent_file`
   - `test_step3_image_path_resolution_in_prompt_execution`
   - `test_step3_regression_ws_folder_not_used_for_file_lookup` ← Prevents regression!
3. **Made code changes**
4. **Ran tests**: All 14 integration tests passed
5. **User testing**: No more "file not found" issues!

**Result**: Bug fixed, tests prevent it from coming back, user happy!

---

**Remember**: Tests are not optional. They're part of the implementation.
