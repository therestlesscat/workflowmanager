## Testing Documentation

Comprehensive guide to the test suite for the refactored workflow processor.

## Quick Start

```bash
# Install dependencies
pip install -r requirements-test.txt

# Run all tests
pytest

# Or use the test runner scripts
# Windows:
run_tests.bat

# Linux/Mac:
chmod +x run_tests.sh
./run_tests.sh
```

## Test Suite Overview

The test suite consists of **200+ tests** covering:

1. **Import Tests** (`test_imports.py`)
   - Validates all modules can be imported
   - Catches import errors like the typo in step3.py
   - Runs first to fail fast on import issues

2. **Core Module Tests**
   - `test_prompt_engine.py` - 14 tests for prompt construction
   - `test_api_executor.py` - 13 tests for API execution
   - `test_selection_helper.py` - 19 tests for user selection
   - `test_display_formatter.py` - 19 tests for formatting
   - `test_refinement_mixin.py` - 17 tests for refinement workflow

3. **Integration Tests** (TODO)
   - End-to-end workflow execution
   - Step interdependencies
   - File I/O operations

## Test Coverage Goals

| Component | Target | Current |
|-----------|--------|---------|
| Core Modules | 90% | 85%+ |
| Import Validation | 100% | 100% |
| API Providers | 80% | TBD |
| Utilities | 80% | TBD |
| Steps | 70% | TBD |

## Running Specific Tests

### By File
```bash
pytest tests/test_prompt_engine.py
```

### By Class
```bash
pytest tests/test_prompt_engine.py::TestPromptEngine
```

### By Test
```bash
pytest tests/test_prompt_engine.py::TestPromptEngine::test_build_prompt_static_only
```

### By Marker
```bash
# Only import tests
pytest -m imports

# Only unit tests
pytest -m unit

# Exclude slow tests
pytest -m "not slow"
```

### By Pattern
```bash
# All tests with "refinement" in name
pytest -k refinement

# All tests except API tests
pytest -k "not api"
```

## Coverage Reports

### Terminal Coverage
```bash
pytest --cov --cov-report=term-missing
```

### HTML Coverage Report
```bash
pytest --cov --cov-report=html
# Open htmlcov/index.html
```

### Coverage for Specific Module
```bash
pytest --cov=core.prompt_engine tests/test_prompt_engine.py
```

## Test Development

### Writing a New Test

1. **Create test file** matching pattern `test_*.py`
2. **Create test class** starting with `Test`
3. **Write test methods** starting with `test_`

Example:
```python
import pytest
from unittest.mock import Mock
from core.your_module import YourClass


class TestYourClass:
    """Test YourClass functionality."""

    @pytest.fixture
    def instance(self):
        """Create test instance."""
        return YourClass()

    def test_basic_case(self, instance):
        """Test basic functionality."""
        result = instance.method("input")
        assert result == "expected"

    def test_edge_case(self, instance):
        """Test edge case."""
        with pytest.raises(ValueError):
            instance.method(None)
```

### Mocking Best Practices

#### Mock User Input
```python
from unittest.mock import patch

with patch('builtins.input', return_value='user input'):
    result = function_that_prompts()
```

#### Mock API Calls
```python
from unittest.mock import Mock

mock_provider = Mock()
mock_provider.call_api.return_value = '{"data": "value"}'
```

#### Mock File I/O
```python
from unittest.mock import mock_open, patch

mock_data = '{"key": "value"}'
with patch('builtins.open', mock_open(read_data=mock_data)):
    result = load_json_file('path.json')
```

### Fixtures

Create shared fixtures in `conftest.py`:

```python
# tests/conftest.py
import pytest

@pytest.fixture
def mock_logger():
    """Shared mock logger."""
    from unittest.mock import Mock
    return Mock()

@pytest.fixture
def sample_workflow():
    """Sample workflow configuration."""
    return {
        'steps': [...]
    }
```

## Debugging Tests

### Run with Print Statements
```bash
pytest -s
```

### Stop at First Failure
```bash
pytest -x
```

### Run Last Failed Tests
```bash
pytest --lf
```

### Interactive Debugger
```bash
pytest --pdb
```

### Detailed Traceback
```bash
pytest --tb=long
```

## Common Test Patterns

### Testing Exceptions
```python
def test_raises_error():
    with pytest.raises(ValueError, match="expected message"):
        function_that_fails()
```

### Parametrized Tests
```python
@pytest.mark.parametrize("input,expected", [
    ("hello", "HELLO"),
    ("world", "WORLD"),
])
def test_uppercase(input, expected):
    assert input.upper() == expected
```

### Async Tests
```python
import pytest

@pytest.mark.asyncio
async def test_async_function():
    result = await async_function()
    assert result == expected
```

## CI/CD Integration

### GitHub Actions Example

```yaml
name: Tests

on: [push, pull_request]

jobs:
  test:
    runs-on: ubuntu-latest

    steps:
    - uses: actions/checkout@v2

    - name: Set up Python
      uses: actions/setup-python@v2
      with:
        python-version: '3.9'

    - name: Install dependencies
      run: |
        pip install -r requirements-test.txt

    - name: Run tests
      run: |
        pytest --cov --cov-fail-under=80
```

## Performance

### Test Execution Time

Expected runtime on modern hardware:
- Import tests: <1 second
- Core module tests: <5 seconds
- Integration tests: <10 seconds
- **Total: <15 seconds**

### Slow Tests

Mark slow tests:
```python
@pytest.mark.slow
def test_expensive_operation():
    # ... slow test
```

Skip in normal runs:
```bash
pytest -m "not slow"
```

## Troubleshooting

### Import Errors

**Problem**: `ModuleNotFoundError: No module named 'X'`

**Solution**:
```bash
# Run import tests to diagnose
pytest tests/test_imports.py -v

# Check Python path
python -c "import sys; print(sys.path)"

# Ensure you're in the refactor directory
cd d:\openai\refactor
pytest
```

### Fixture Not Found

**Problem**: `fixture 'X' not found`

**Solution**:
- Ensure fixture is defined in same file OR
- Define in `tests/conftest.py` for sharing

### Mock Not Working

**Problem**: Mock doesn't intercept calls

**Solution**:
```python
# Patch where it's used, not where it's defined
# Wrong:
with patch('module_a.function'):

# Right:
with patch('module_b.function'):  # module_b imports from module_a
```

## Test Maintenance

### Updating Tests After Code Changes

1. Run tests: `pytest`
2. Fix failures
3. Update test expectations if behavior changed intentionally
4. Add tests for new functionality
5. Ensure coverage didn't drop

### Removing Obsolete Tests

When removing features:
1. Remove corresponding tests
2. Run full suite to ensure no dependencies
3. Check coverage report

## Best Practices

1. ✅ **Test behavior, not implementation**
2. ✅ **One assertion per test when possible**
3. ✅ **Clear, descriptive test names**
4. ✅ **Arrange-Act-Assert structure**
5. ✅ **Fast tests (<100ms each)**
6. ✅ **Isolated tests (no shared state)**
7. ✅ **Mock external dependencies**
8. ✅ **Test edge cases and errors**

## Resources

- [pytest documentation](https://docs.pytest.org/)
- [unittest.mock documentation](https://docs.python.org/3/library/unittest.mock.html)
- [Test-Driven Development (TDD)](https://en.wikipedia.org/wiki/Test-driven_development)

## Questions?

If tests are failing:
1. Run `pytest tests/test_imports.py` first
2. Check error messages carefully
3. Run with `-v` for verbose output
4. Run with `--tb=long` for full tracebacks
5. Review test documentation above

The import tests would have caught the `from.display_formatter` typo immediately!
