#!/bin/bash
# Start the workflow Editor dev server
#
# Usage: ./start_editor.sh [--port PORT] [--api-local-url URL]
#                          [--api-prod-url URL] [--virtual-api-local-url URL]
#                          [--virtual-api-prod-url URL]
#
# Defaults:
#   PORT: 5174
#   API_LOCAL_URL: http://192.168.1.163:9000
#   API_PROD_URL: https://api.arandomsitein.space
#   VIRTUAL_API_LOCAL_URL: http://192.168.1.163:9001
#   VIRTUAL_API_PROD_URL: https://virtual.api.arandomsitein.space
#
# The correct API URL is selected at runtime based on hostname.

set -e

# Navigate to project root (script is at root level)
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$SCRIPT_DIR"
UI_DIR="$PROJECT_ROOT/ui"
EDITOR_DIR="$PROJECT_ROOT/ui/editor"

# Default values
PORT="${PORT:-5174}"
API_LOCAL_URL="${VITE_API_LOCAL_URL:-http://192.168.1.163:9000}"
API_PROD_URL="${VITE_API_PROD_URL:-https://api.arandomsitein.space}"
VIRTUAL_API_LOCAL_URL="${VITE_VIRTUAL_API_LOCAL_URL:-http://192.168.1.163:9001}"
VIRTUAL_API_PROD_URL="${VITE_VIRTUAL_API_PROD_URL:-https://virtual.api.arandomsitein.space}"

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
        --virtual-api-local-url)
            VIRTUAL_API_LOCAL_URL="$2"
            shift 2
            ;;
        --virtual-api-prod-url)
            VIRTUAL_API_PROD_URL="$2"
            shift 2
            ;;
        *)
            echo "Unknown option: $1"
            exit 1
            ;;
    esac
done

echo "=== Workflow Editor ==="
echo "Editor dir: $EDITOR_DIR"
echo "Port: $PORT"
echo "API Local URL: $API_LOCAL_URL"
echo "API Prod URL: $API_PROD_URL"
echo "Virtual API Local URL: $VIRTUAL_API_LOCAL_URL"
echo "Virtual API Prod URL: $VIRTUAL_API_PROD_URL"
echo ""

# Check if node_modules exists (at workspace root)
if [ ! -d "$UI_DIR/node_modules" ]; then
    echo "Installing npm dependencies..."
    npm --prefix "$UI_DIR" install
fi

echo ""
echo "Starting Editor dev server on http://localhost:$PORT ..."
echo "Press Ctrl+C to stop"
echo ""

# Run the dev server (using workspace flag)
VITE_API_LOCAL_URL="$API_LOCAL_URL" \
VITE_API_PROD_URL="$API_PROD_URL" \
VITE_VIRTUAL_API_LOCAL_URL="$VIRTUAL_API_LOCAL_URL" \
VITE_VIRTUAL_API_PROD_URL="$VIRTUAL_API_PROD_URL" \
npm --prefix "$UI_DIR" run dev -w editor -- --port "$PORT"
