# Test Suite for Refactored Workflow Processor

Comprehensive test suite covering all core modules, steps, and utilities.

## Running Tests

### Install test dependencies
```bash
pip install -r requirements-test.txt
```

### Run all tests
```bash
pytest
```

### Run specific test categories
```bash
# Only import tests (fast, catches import errors)
pytest -m imports

# Only unit tests
pytest -m unit

# Only integration tests
pytest -m integration

# Run specific test file
pytest tests/test_prompt_engine.py

# Run specific test
pytest tests/test_prompt_engine.py::TestPromptEngine::test_build_prompt_static_only
```

### Run with coverage
```bash
# Run tests with coverage report
pytest --cov

# Generate HTML coverage report
pytest --cov --cov-report=html
# Open htmlcov/index.html in browser

# Show which lines are not covered
pytest --cov --cov-report=term-missing
```

### Run tests in verbose mode
```bash
pytest -v
```

### Run tests in quiet mode
```bash
pytest -q
```

## Test Structure

```
tests/
├── __init__.py
├── README.md                           # This file
├── WHY_INTEGRATION_TESTS_MATTER.md     # Explains unit vs integration testing
├── test_imports.py                     # Import validation (catches missing imports)
├── test_prompt_engine.py               # PromptEngine unit tests
├── test_api_executor.py                # APIExecutor unit tests
├── test_selection_helper.py            # SelectionHelper unit tests
├── test_display_formatter.py           # DisplayFormatter unit tests
├── test_refinement_mixin.py            # RefinementMixin unit tests
└── test_integration_workflow.py        # End-to-end workflow integration tests ✨ NEW
```

## Test Types

### Unit Tests (Fast & Focused)
Test individual methods and functions in isolation with mocked dependencies.

**Purpose:** Verify each component works correctly on its own.

**Run:** `pytest tests/test_*.py -m "not integration"`

### Integration Tests (Comprehensive)
Test complete workflows end-to-end with real component interactions and mocked external dependencies.

**Purpose:** Verify components work together and data flows correctly through the system.

**Run:** `pytest tests/test_integration_workflow.py -v`

**⚠️ Why Both Matter:** See `WHY_INTEGRATION_TESTS_MATTER.md` for real examples of issues that unit tests missed but integration tests caught.

## Test Coverage

Current test coverage:

- **Core modules (Unit)**: >90% coverage
  - PromptEngine: Fully tested
  - APIExecutor: Fully tested
  - SelectionHelper: Fully tested
  - DisplayFormatter: Fully tested
  - RefinementMixin: Fully tested

- **Import tests**: 100% coverage
  - All modules importable
  - No circular dependencies
  - No missing imports

- **Integration tests (NEW)**:
  - Workflow initialization (duration, state)
  - Step1 execution (user inputs, data storage)
  - Output contract validation
  - Data flow verification
  - Array parameter handling

## Writing New Tests

### Unit Test Template

```python
import pytest
from unittest.mock import Mock, patch
from your_module import YourClass


class TestYourClass:
    """Test YourClass functionality."""

    @pytest.fixture
    def your_class(self):
        """Create instance for testing."""
        return YourClass()

    def test_basic_functionality(self, your_class):
        """Test basic case."""
        result = your_class.method()
        assert result == expected_value

    def test_edge_case(self, your_class):
        """Test edge case."""
        # ... test implementation
```

### Mocking User Input

```python
from unittest.mock import patch

with patch('builtins.input', return_value='user input'):
    result = function_that_prompts()
```

### Mocking API Calls

```python
from unittest.mock import Mock

mock_provider = Mock()
mock_provider.call_api.return_value = '{"result": "data"}'
```

## Continuous Integration

Tests run automatically on every commit via GitHub Actions (if configured).

### Local CI Simulation

```bash
# Run all checks that CI would run
pytest --cov --cov-fail-under=80
black --check .
flake8 .
mypy .
```

## Debugging Failed Tests

### Run with print statements
```bash
pytest -s
```

### Run with detailed traceback
```bash
pytest --tb=long
```

### Run last failed tests only
```bash
pytest --lf
```

### Run with debugger on failure
```bash
pytest --pdb
```

## Test Philosophy

1. **Fast**: Tests should run quickly (<5 seconds total)
2. **Isolated**: Each test is independent
3. **Repeatable**: Same results every time
4. **Comprehensive**: High coverage, edge cases tested
5. **Maintainable**: Clear, simple test code

## Common Test Issues

### Import Errors
- **Symptom**: `ModuleNotFoundError`
- **Solution**: Run `pytest tests/test_imports.py` to identify the issue
- **Prevention**: Import tests run first

### Mocking Issues
- **Symptom**: `AttributeError` when mocking
- **Solution**: Use `Mock` or `MagicMock` from `unittest.mock`
- **Example**: `mock_obj = Mock(spec=RealClass)`

### Fixture Issues
- **Symptom**: Fixture not found
- **Solution**: Ensure fixture is defined in same file or `conftest.py`

## Performance

Current test suite performance:
- **Import tests**: <1 second
- **Unit tests**: <5 seconds
- **Integration tests**: <10 seconds
- **Total**: <15 seconds

## Future Improvements

- [x] ~~Add integration tests for full workflow execution~~ ✅ DONE (test_integration_workflow.py)
- [ ] Expand integration tests to cover Steps 2-8
- [ ] Add tests for refinement workflows (Steps 2, 3, 6)
- [ ] Add performance/benchmark tests
- [ ] Add tests for error handling edge cases
- [ ] Add tests for concurrent execution
- [ ] Add property-based tests with Hypothesis
