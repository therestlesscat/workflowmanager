#!/bin/bash
# Test runner script for Linux/Mac
# Run this script to execute all tests with coverage

echo "========================================"
echo "Running Workflow Processor Tests"
echo "========================================"
echo

# Check if pytest is installed
if ! python -m pytest --version >/dev/null 2>&1; then
    echo "ERROR: pytest not found"
    echo "Please install test dependencies:"
    echo "    pip install -r requirements-test.txt"
    exit 1
fi

echo "Running import tests first..."
python -m pytest tests/test_imports.py -v
if [ $? -ne 0 ]; then
    echo
    echo "FAIL: Import tests failed!"
    echo "Fix import errors before running other tests."
    exit 1
fi

echo
echo "========================================"
echo "Import tests passed! Running full suite..."
echo "========================================"
echo

# Run all tests with coverage
python -m pytest -v --cov --cov-report=term-missing --cov-report=html

if [ $? -eq 0 ]; then
    echo
    echo "========================================"
    echo "All tests passed!"
    echo "Coverage report: htmlcov/index.html"
    echo "========================================"
else
    echo
    echo "========================================"
    echo "Some tests failed!"
    echo "========================================"
    exit 1
fi
