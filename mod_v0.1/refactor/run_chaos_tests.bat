@echo off
REM Quick script to run chaos tests with recommended settings

echo ================================
echo Chaos Testing for Workflow Processor
echo ================================
echo.

REM Check if hypothesis is installed
python -c "import hypothesis" 2>nul
if errorlevel 1 (
    echo Installing Hypothesis...
    pip install hypothesis
)

REM Check if pytest is installed
python -c "import pytest" 2>nul
if errorlevel 1 (
    echo Installing Pytest...
    pip install pytest
)

echo Dependencies installed
echo.

REM Run chaos tests based on argument
if "%1"=="quick" (
    echo Running QUICK chaos tests ^(100 examples per test^)...
    pytest tests\test_chaos_prompt_engine.py tests\test_chaos_workflow.py -v --hypothesis-max-examples=100 --hypothesis-show-statistics
) else if "%1"=="thorough" (
    echo Running THOROUGH chaos tests ^(500 examples per test^)...
    pytest tests\test_chaos_prompt_engine.py tests\test_chaos_workflow.py -v --hypothesis-max-examples=500 --hypothesis-show-statistics
) else (
    echo Running DEFAULT chaos tests ^(uses @settings in tests^)...
    pytest tests\test_chaos_prompt_engine.py tests\test_chaos_workflow.py -v --hypothesis-show-statistics
)

echo.
echo ================================
echo Chaos testing complete!
echo.
echo Usage:
echo   run_chaos_tests.bat          - Run with default settings
echo   run_chaos_tests.bat quick    - Run 100 examples per test
echo   run_chaos_tests.bat thorough - Run 500 examples per test
echo ================================
