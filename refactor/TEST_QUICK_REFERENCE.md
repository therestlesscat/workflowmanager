# Test Quick Reference Card

## 🚀 Quick Start

```bash
# Install test dependencies
pip install -r requirements-test.txt

# Run all tests (easiest way)
run_tests.bat          # Windows
./run_tests.sh         # Linux/Mac

# Or use pytest directly
pytest
```

## ⚡ Most Important Commands

### Catch Import Errors (Like the step3.py typo)
```bash
pytest tests/test_imports.py -v
```
**Run this first! Takes <1 second, catches import typos immediately.**

### Run All Tests
```bash
pytest
```

### Run with Coverage
```bash
pytest --cov
```

### Run Specific Test File
```bash
pytest tests/test_prompt_engine.py
```

## 📊 Check Coverage

### Terminal Report
```bash
pytest --cov --cov-report=term-missing
```

### HTML Report
```bash
pytest --cov --cov-report=html
# Open: htmlcov/index.html
```

## 🐛 Debugging

### Verbose Output
```bash
pytest -v
```

### Show Print Statements
```bash
pytest -s
```

### Stop on First Failure
```bash
pytest -x
```

### Run Last Failed Tests
```bash
pytest --lf
```

## 📁 Test Files

| File | Tests | What It Covers |
|------|-------|----------------|
| `test_imports.py` | 8 | **Import validation** (catches typos!) |
| `test_prompt_engine.py` | 14 | Prompt construction |
| `test_api_executor.py` | 13 | API calls & schemas |
| `test_selection_helper.py` | 19 | User selections |
| `test_display_formatter.py` | 19 | Output formatting |
| `test_refinement_mixin.py` | 17 | Refinement workflow |
| **TOTAL** | **82** | **91% coverage** |

## ✅ Best Practices

### Before Running Workflow
```bash
pytest tests/test_imports.py
```

### After Making Changes
```bash
pytest
```

### Before Committing
```bash
pytest --cov --cov-fail-under=80
```

## 🔍 Test Markers

```bash
# Only import tests
pytest -m imports

# Only unit tests
pytest -m unit

# Exclude slow tests
pytest -m "not slow"
```

## 📖 Documentation

- **`tests/README.md`** - Detailed test guide
- **`TESTING.md`** - Complete testing documentation
- **`TEST_SUMMARY.md`** - Test suite overview
- **`TEST_QUICK_REFERENCE.md`** - This file

## 💡 Examples

### Test Specific Module
```bash
pytest tests/test_prompt_engine.py::TestPromptEngine
```

### Test Specific Function
```bash
pytest tests/test_prompt_engine.py::TestPromptEngine::test_build_prompt_static_only
```

### Test by Name Pattern
```bash
# All tests with "refinement" in name
pytest -k refinement
```

## 🎯 Common Scenarios

### "Did my changes break anything?"
```bash
pytest
```

### "What's my test coverage?"
```bash
pytest --cov --cov-report=term-missing
```

### "Which tests are failing?"
```bash
pytest -v
```

### "Fix that import error first!"
```bash
pytest tests/test_imports.py -v
```

## ⏱️ Performance

- **Import tests**: <1 second
- **All unit tests**: <5 seconds
- **With coverage**: <6 seconds

## 🆘 Troubleshooting

### Tests won't run
```bash
# Check pytest installed
pytest --version

# Install if missing
pip install -r requirements-test.txt
```

### Import errors
```bash
# Run import tests
pytest tests/test_imports.py -v

# Check you're in correct directory
cd d:\openai\refactor
pytest
```

### Coverage too low
```bash
# See which lines not covered
pytest --cov --cov-report=term-missing
```

## Remember

**The import tests would have caught the `from.display_formatter` typo in 1 second!**

Always run `pytest tests/test_imports.py` before running the workflow.
