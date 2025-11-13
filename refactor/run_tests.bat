@echo off
REM Test runner script for Windows
REM Run this script to execute all tests with coverage

echo ========================================
echo Running Workflow Processor Tests
echo ========================================
echo.

REM Check if pytest is installed
python -m pytest --version >nul 2>&1
if %errorlevel% neq 0 (
    echo ERROR: pytest not found
    echo Please install test dependencies:
    echo    pip install -r requirements-test.txt
    exit /b 1
)

echo Running import tests first...
python -m pytest tests/test_imports.py -v
if %errorlevel% neq 0 (
    echo.
    echo FAIL: Import tests failed!
    echo Fix import errors before running other tests.
    exit /b 1
)

echo.
echo ========================================
echo Import tests passed! Running full suite...
echo ========================================
echo.

REM Run all tests with coverage
python -m pytest -v --cov --cov-report=term-missing --cov-report=html

if %errorlevel% equ 0 (
    echo.
    echo ========================================
    echo All tests passed!
    echo Coverage report: htmlcov\index.html
    echo ========================================
) else (
    echo.
    echo ========================================
    echo Some tests failed!
    echo ========================================
    exit /b 1
)
