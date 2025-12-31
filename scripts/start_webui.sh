#!/bin/bash
# Start the workflow WebUI dev server
#
# Usage: ./scripts/start_webui.sh [--port PORT]
#
# Defaults:
#   PORT: 5173
#   API_URL: http://localhost:9000

set -e

# Navigate to project root
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(dirname "$SCRIPT_DIR")"
WEBUI_DIR="$PROJECT_ROOT/webui"

cd "$WEBUI_DIR"

# Default values
PORT="${PORT:-5173}"
API_URL="${VITE_API_URL:-http://localhost:9000}"

# Parse arguments
while [[ $# -gt 0 ]]; do
    case $1 in
        --port)
            PORT="$2"
            shift 2
            ;;
        --api-url)
            API_URL="$2"
            shift 2
            ;;
        *)
            echo "Unknown option: $1"
            exit 1
            ;;
    esac
done

echo "=== Workflow WebUI ==="
echo "WebUI dir: $WEBUI_DIR"
echo "Port: $PORT"
echo "API URL: $API_URL"
echo ""

# Check if node_modules exists
if [ ! -d "node_modules" ]; then
    echo "Installing npm dependencies..."
    npm install
fi

echo ""
echo "Starting WebUI dev server on http://localhost:$PORT ..."
echo "Press Ctrl+C to stop"
echo ""

# Run the dev server
VITE_API_URL="$API_URL" npm run dev -- --port "$PORT"
