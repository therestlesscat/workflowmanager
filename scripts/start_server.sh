#!/bin/bash
# Start the workflow API server in WSL with virtual environment
#
# Usage: ./scripts/start_server.sh [--port PORT] [--db DATABASE]
#
# Defaults:
#   PORT: 9000
#   DATABASE: workflow_db (use workflow_prod_db for production)

set -e

# Navigate to project root
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(dirname "$SCRIPT_DIR")"
cd "$PROJECT_ROOT"

# Default values
PORT="${PORT:-9000}"
DB="${DB:-workflow_db}"
MONGO_URI="${MONGO_URI:-mongodb://localhost:27017}"

# Parse arguments
while [[ $# -gt 0 ]]; do
    case $1 in
        --port)
            PORT="$2"
            shift 2
            ;;
        --db)
            DB="$2"
            shift 2
            ;;
        --mongo)
            MONGO_URI="$2"
            shift 2
            ;;
        *)
            echo "Unknown option: $1"
            exit 1
            ;;
    esac
done

echo "=== Workflow API Server ==="
echo "Project root: $PROJECT_ROOT"
echo "Port: $PORT"
echo "Database: $DB"
echo "MongoDB URI: $MONGO_URI"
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
echo "Installing dependencies..."
pip install --quiet --upgrade pip
pip install --quiet -r requirements.txt

# Check if server/requirements.txt exists and install those too
if [ -f "server/requirements.txt" ]; then
    pip install --quiet -r server/requirements.txt
fi

echo ""
echo "Starting server on http://0.0.0.0:$PORT ..."
echo "Press Ctrl+C to stop"
echo ""

# Run the server
python server.py --host 0.0.0.0 --port "$PORT" --mongo "$MONGO_URI" --db "$DB" -v
