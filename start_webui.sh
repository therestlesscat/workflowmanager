#!/bin/bash
# Start the workflow WebUI dev server
#
# Usage: ./start_webui.sh [--port PORT] [--api-local-url URL] [--api-prod-url URL]
#
# Defaults:
#   PORT: 5173
#   API_LOCAL_URL: http://localhost:9000
#   API_PROD_URL: https://api.arandomsitein.space
#
# The correct URL is selected at runtime based on hostname.

set -e

# Navigate to project root (script is at root level)
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$SCRIPT_DIR"
UI_DIR="$PROJECT_ROOT/ui"
WEBUI_DIR="$PROJECT_ROOT/ui/webui"

# Default values
PORT="${PORT:-5173}"
API_LOCAL_URL="${VITE_API_LOCAL_URL:-http://192.168.1.163:9000}"
API_PROD_URL="${VITE_API_PROD_URL:-https://api.arandomsitein.space}"

# Parse arguments
while [[ $# -gt 0 ]]; do
    case $1 in
        --port)
            PORT="$2"
            shift 2
            ;;
        --api-local-url)
            API_LOCAL_URL="$2"
            shift 2
            ;;
        --api-prod-url)
            API_PROD_URL="$2"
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
echo "API Local URL: $API_LOCAL_URL"
echo "API Prod URL: $API_PROD_URL"
echo ""

# Check if node_modules exists (at workspace root)
if [ ! -d "$UI_DIR/node_modules" ]; then
    echo "Installing npm dependencies..."
    npm --prefix "$UI_DIR" install
fi

echo ""
echo "Starting WebUI dev server on http://localhost:$PORT ..."
echo "Press Ctrl+C to stop"
echo ""

# Run the dev server (using workspace flag)
VITE_API_LOCAL_URL="$API_LOCAL_URL" VITE_API_PROD_URL="$API_PROD_URL" npm --prefix "$UI_DIR" run dev -w webui -- --port "$PORT"
