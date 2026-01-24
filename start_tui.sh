#!/bin/bash
# Start the workflow TUI client in WSL with virtual environment
#
# Usage: ./start_tui.sh --workflow <path> --project <path> [options]
#
# Required:
#   --workflow    Path to workflow JSON file
#   --project     Path to project output folder
#
# Optional:
#   --server      Server URL (default: http://127.0.0.1:9000)
#   --ai-config   Path to AI config file
#   --force-new   Force new workflow (ignore saved state)
#   -v            Verbose mode

set -e

# Navigate to project root (script is at root level)
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$SCRIPT_DIR"
cd "$PROJECT_ROOT"

# Default values
SERVER_URL="${SERVER_URL:-http://127.0.0.1:9000}"
VERBOSE=""
FORCE_NEW=""
WORKFLOW=""
PROJECT=""
AI_CONFIG=""

# Parse arguments
while [[ $# -gt 0 ]]; do
    case $1 in
        --workflow)
            WORKFLOW="$2"
            shift 2
            ;;
        --project)
            PROJECT="$2"
            shift 2
            ;;
        --server)
            SERVER_URL="$2"
            shift 2
            ;;
        --ai-config)
            AI_CONFIG="$2"
            shift 2
            ;;
        --force-new)
            FORCE_NEW="--force-new"
            shift
            ;;
        -v|--verbose)
            VERBOSE="-v"
            shift
            ;;
        *)
            echo "Unknown option: $1"
            echo ""
            echo "Usage: $0 --workflow <path> --project <path> [options]"
            echo ""
            echo "Options:"
            echo "  --workflow    Path to workflow JSON file (required)"
            echo "  --project     Path to project output folder (required)"
            echo "  --server      Server URL (default: http://127.0.0.1:9000)"
            echo "  --ai-config   Path to AI config file"
            echo "  --force-new   Force new workflow"
            echo "  -v            Verbose mode"
            exit 1
            ;;
    esac
done

# Validate required arguments
if [ -z "$WORKFLOW" ] || [ -z "$PROJECT" ]; then
    echo "Error: --workflow and --project are required"
    echo ""
    echo "Usage: $0 --workflow <path> --project <path> [options]"
    exit 1
fi

echo "=== Workflow TUI Client ==="
echo "Project root: $PROJECT_ROOT"
echo "Workflow: $WORKFLOW"
echo "Project folder: $PROJECT"
echo "Server: $SERVER_URL"
echo ""

# Create virtual environment if it doesn't exist
VENV_DIR="$PROJECT_ROOT/.venv"
if [ ! -d "$VENV_DIR" ]; then
    echo "Creating virtual environment..."
    python3 -m venv "$VENV_DIR"
fi

# Activate virtual environment
echo "Activating virtual environment..."
source "$VENV_DIR/bin/activate"

# Install/upgrade dependencies
# Use --quiet only if not verbose
if [ -n "$VERBOSE" ]; then
    PIP_ARGS=""
else
    PIP_ARGS="--quiet"
fi

echo "Upgrading pip..."
pip install $PIP_ARGS --upgrade pip

echo "Installing requirements.txt..."
pip install $PIP_ARGS -r requirements.txt

echo "Installing project in editable mode (pip install -e .)..."
pip install $PIP_ARGS -e .

echo ""
echo "Starting TUI client..."
echo ""

# Build command
CMD="python ui/tui/run.py --workflow-template \"$WORKFLOW\" --project-folder \"$PROJECT\" --server-url \"$SERVER_URL\""

if [ -n "$AI_CONFIG" ]; then
    CMD="$CMD --ai-config \"$AI_CONFIG\""
fi

if [ -n "$FORCE_NEW" ]; then
    CMD="$CMD $FORCE_NEW"
fi

if [ -n "$VERBOSE" ]; then
    CMD="$CMD $VERBOSE"
fi

# Run the TUI
eval $CMD
