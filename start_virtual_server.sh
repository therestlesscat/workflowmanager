#!/bin/bash
# Start the virtual workflow API server with virtual environment
#
# Usage: ./start_virtual_server.sh [OPTIONS]
#
# Server Options:
#   --port PORT                Server port (default: 9001)
#   --db DATABASE              MongoDB database name for auth (default: workflow_db)
#   --mongo URI                MongoDB connection URI for auth (default: mongodb://localhost:27017)
#   --mongo-virtual URI        MongoDB connection URI for virtual execution (default: mongodb://localhost:27018)
#
# SSE/Streaming Options:
#   --progress-interval SECS      How often to emit SSE progress events (default: 0.1)
#   --poll-interval SECS          Internal loop poll interval (default: 0.05)
#   --cancel-check-interval SECS  AI provider cancel check interval (default: 0.1)
#
# Auth/Cookie Options:
#   --jwt-secret KEY           JWT secret key (default: dev-secret-key-change-in-production)
#   --cookie-secure            Enable secure cookies (default: false, set for HTTPS)
#   --cookie-samesite VALUE    Cookie SameSite policy: lax|strict|none (default: lax)
#   --cookie-domain DOMAIN     Cookie domain (default: current domain)
#
# CORS Options:
#   --cors-origins ORIGINS     Comma-separated allowed origins (default: auto-detect)
#
# Logging Options:
#   -v, --verbose              Enable verbose logging (DEBUG level)
#
# Note: --mongo and --db are used for user authentication (production database).
#       --mongo-virtual is used for virtual workflow execution (ephemeral data).
#
# Examples:
#   ./start_virtual_server.sh
#   ./start_virtual_server.sh --port 9002 --db workflow_prod_db
#   ./start_virtual_server.sh --mongo-virtual mongodb://192.168.1.181:27018
#   ./start_virtual_server.sh --cors-origins "http://localhost:3000,http://localhost:5173"

set -e

# Navigate to project root (script is at root level)
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$SCRIPT_DIR"
cd "$PROJECT_ROOT"

# Default values - Server
PORT="${PORT:-9001}"
DB="${DB:-workflow_db}"
MONGO_URI="${MONGO_URI:-mongodb://192.168.1.181:27017}"
MONGO_VIRTUAL_URI="${MONGO_VIRTUAL_URI:-mongodb://192.168.1.181:27017}"

# Default values - Auth (use env vars if set)
JWT_SECRET="${JWT_SECRET_KEY:-}"
COOKIE_SECURE="${COOKIE_SECURE:-false}"
COOKIE_SAMESITE="${COOKIE_SAMESITE:-lax}"
COOKIE_DOMAIN="${COOKIE_DOMAIN:-}"

# Default values - CORS
CORS_ORIGINS="${CORS_ORIGINS:-http://localhost:5173,http://localhost:5174,http://localhost:3000,http://192.168.1.163:5173,http://192.168.1.181:5173,http://192.168.1.163:5174,http://192.168.1.181:5174,https://arandomsitein.space}"

# Logging flags
VERBOSE=""

# SSE/Streaming - only set if provided (server defaults if omitted)
PROGRESS_INTERVAL="${PROGRESS_INTERVAL:-2}"
POLL_INTERVAL="${POLL_INTERVAL:-1}"
CANCEL_CHECK_INTERVAL="${CANCEL_CHECK_INTERVAL:-2}"

# SD Forge WebUI
SD_FORGE_API_URL=http://192.168.1.181:7860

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
        --mongo-virtual)
            MONGO_VIRTUAL_URI="$2"
            shift 2
            ;;
        --progress-interval)
            PROGRESS_INTERVAL="$2"
            shift 2
            ;;
        --poll-interval)
            POLL_INTERVAL="$2"
            shift 2
            ;;
        --cancel-check-interval)
            CANCEL_CHECK_INTERVAL="$2"
            shift 2
            ;;
        --jwt-secret)
            JWT_SECRET="$2"
            shift 2
            ;;
        --cookie-secure)
            COOKIE_SECURE="true"
            shift
            ;;
        --cookie-samesite)
            COOKIE_SAMESITE="$2"
            shift 2
            ;;
        --cookie-domain)
            COOKIE_DOMAIN="$2"
            shift 2
            ;;
        --cors-origins)
            CORS_ORIGINS="$2"
            shift 2
            ;;
        -v|--verbose)
            VERBOSE="-v"
            shift
            ;;
        -h|--help)
            head -30 "$0" | tail -n +2 | sed 's/^# //' | sed 's/^#//'
            exit 0
            ;;
        *)
            echo "Unknown option: $1"
            echo "Use --help for usage information"
            exit 1
            ;;
    esac
done

echo "=== Virtual Workflow API Server ==="
echo "Project root: $PROJECT_ROOT"
echo ""
echo "Server:"
echo "  Port: $PORT"
echo "  Auth Database: $DB"
echo "  Auth MongoDB URI: $MONGO_URI"
echo "  Virtual MongoDB URI: $MONGO_VIRTUAL_URI"

if [ -n "$PROGRESS_INTERVAL" ] || [ -n "$POLL_INTERVAL" ] || [ -n "$CANCEL_CHECK_INTERVAL" ]; then
    echo ""
    echo "SSE/Streaming:"
    [ -n "$PROGRESS_INTERVAL" ] && echo "  Progress interval: ${PROGRESS_INTERVAL}s"
    [ -n "$POLL_INTERVAL" ] && echo "  Poll interval: ${POLL_INTERVAL}s"
    [ -n "$CANCEL_CHECK_INTERVAL" ] && echo "  Cancel check interval: ${CANCEL_CHECK_INTERVAL}s"
fi
echo ""

# Export environment variables for settings read via os.environ
[ -n "$JWT_SECRET" ] && export JWT_SECRET_KEY="$JWT_SECRET"
[ -n "$COOKIE_DOMAIN" ] && export COOKIE_DOMAIN="$COOKIE_DOMAIN"
[ "$COOKIE_SECURE" = "true" ] && export COOKIE_SECURE="true"
[ "$COOKIE_SAMESITE" != "lax" ] && export COOKIE_SAMESITE="$COOKIE_SAMESITE"
[ -n "$CORS_ORIGINS" ] && export CORS_ORIGINS="$CORS_ORIGINS"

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

if [ -f "backend/server/requirements.txt" ]; then
    echo "Installing backend/server/requirements.txt..."
    pip install $PIP_ARGS -r backend/server/requirements.txt
fi

echo ""
echo "Starting virtual server on http://0.0.0.0:$PORT ..."
echo "Press Ctrl+C to stop"
echo ""

# Build command with required arguments
CMD=(python -m backend.virtual_server.server --host 0.0.0.0 --port "$PORT" --mongo "$MONGO_URI" --db "$DB" --mongo-virtual "$MONGO_VIRTUAL_URI")

# Add optional SSE/streaming arguments only if provided
[ -n "$PROGRESS_INTERVAL" ] && CMD+=(--progress-interval "$PROGRESS_INTERVAL")
[ -n "$POLL_INTERVAL" ] && CMD+=(--poll-interval "$POLL_INTERVAL")
[ -n "$CANCEL_CHECK_INTERVAL" ] && CMD+=(--cancel-check-interval "$CANCEL_CHECK_INTERVAL")

# Add logging flags
[ -n "$VERBOSE" ] && CMD+=($VERBOSE)

# Run the server
"${CMD[@]}"
