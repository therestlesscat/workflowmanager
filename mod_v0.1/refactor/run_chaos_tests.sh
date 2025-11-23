#!/bin/bash
# Quick script to run chaos tests with recommended settings

echo "================================"
echo "Chaos Testing for Workflow Processor"
echo "================================"
echo ""

# Check if hypothesis is installed
if ! python -c "import hypothesis" 2>/dev/null; then
    echo "❌ Hypothesis not installed. Installing..."
    pip install hypothesis
fi

# Check if pytest is installed
if ! python -c "import pytest" 2>/dev/null; then
    echo "❌ Pytest not installed. Installing..."
    pip install pytest
fi

echo "✓ Dependencies installed"
echo ""

# Run chaos tests
echo "Running chaos tests..."
echo ""

if [ "$1" == "quick" ]; then
    echo "Running QUICK chaos tests (100 examples per test)..."
    pytest tests/test_chaos_prompt_engine.py tests/test_chaos_workflow.py \
        -v \
        --hypothesis-max-examples=100 \
        --hypothesis-show-statistics
elif [ "$1" == "thorough" ]; then
    echo "Running THOROUGH chaos tests (500 examples per test)..."
    pytest tests/test_chaos_prompt_engine.py tests/test_chaos_workflow.py \
        -v \
        --hypothesis-max-examples=500 \
        --hypothesis-show-statistics
else
    echo "Running DEFAULT chaos tests (uses @settings in tests)..."
    pytest tests/test_chaos_prompt_engine.py tests/test_chaos_workflow.py \
        -v \
        --hypothesis-show-statistics
fi

echo ""
echo "================================"
echo "Chaos testing complete!"
echo ""
echo "Usage:"
echo "  ./run_chaos_tests.sh          - Run with default settings"
echo "  ./run_chaos_tests.sh quick    - Run 100 examples per test"
echo "  ./run_chaos_tests.sh thorough - Run 500 examples per test"
echo "================================"
