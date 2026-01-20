#!/bin/bash
# Start the task queue worker in WSL with virtual environment
#
# Usage: ./scripts/start_worker.sh [OPTIONS]
#
# Database Options:
#   --db DATABASE              MongoDB database name (default: workflow_db)
#   --mongo URI                MongoDB connection URI (default: mongodb://localhost:27017)
#
# Worker Options:
#   --heartbeat-interval SECS  Heartbeat update interval (default: 5)
#   --stale-threshold SECS     Stale task threshold (default: 30)
#   --poll-interval SECS       Queue poll interval (default: 1)
#
# Media Storage Options:
#   --images-path PATH         Path for storing generated images
#   --videos-path PATH         Path for storing generated videos
#   --server-url URL           Server base URL for media URLs (default: http://localhost:9000)
#
# Logging Options:
#   -v, --verbose              Enable verbose logging (DEBUG level)
#
# Examples:
#   ./scripts/start_worker.sh
#   ./scripts/start_worker.sh --db workflow_prod_db
#   ./scripts/start_worker.sh --heartbeat-interval 10 --stale-threshold 60
#   ./scripts/start_worker.sh --images-path /data/images --videos-path /data/videos

set -e

# Navigate to project root
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(dirname "$SCRIPT_DIR")"
cd "$PROJECT_ROOT"

# Default values - Database
DB="${MONGODB_DATABASE:-workflow_db}"
MONGO_URI="${MONGODB_URI:-mongodb://localhost:27017}"

# Default values - Worker (use env vars if set)
HEARTBEAT_INTERVAL="${WORKER_HEARTBEAT_INTERVAL:-}"
STALE_THRESHOLD="${WORKER_STALE_THRESHOLD:-}"
POLL_INTERVAL="${WORKER_POLL_INTERVAL:-}"

# Default values - Media Storage (use env vars if set)
IMAGES_PATH="${MEDIA_IMAGES_PATH:-}"
VIDEOS_PATH="${MEDIA_VIDEOS_PATH:-}"
SERVER_URL="${SERVER_BASE_URL:-http://localhost:9000}"

# Logging flags
VERBOSE=""

# Parse arguments
while [[ $# -gt 0 ]]; do
    case $1 in
        --db)
            DB="$2"
            shift 2
            ;;
        --mongo)
            MONGO_URI="$2"
            shift 2
            ;;
        --heartbeat-interval)
            HEARTBEAT_INTERVAL="$2"
            shift 2
            ;;
        --stale-threshold)
            STALE_THRESHOLD="$2"
            shift 2
            ;;
        --poll-interval)
            POLL_INTERVAL="$2"
            shift 2
            ;;
        --images-path)
            IMAGES_PATH="$2"
            shift 2
            ;;
        --videos-path)
            VIDEOS_PATH="$2"
            shift 2
            ;;
        --server-url)
            SERVER_URL="$2"
            shift 2
            ;;
        -v|--verbose)
            VERBOSE="1"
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

echo "=== Task Queue Worker ==="
echo "Project root: $PROJECT_ROOT"
echo ""
echo "Database:"
echo "  MongoDB URI: $MONGO_URI"
echo "  Database: $DB"

# Show worker settings if customized
if [ -n "$HEARTBEAT_INTERVAL" ] || [ -n "$STALE_THRESHOLD" ] || [ -n "$POLL_INTERVAL" ]; then
    echo ""
    echo "Worker Settings:"
    [ -n "$HEARTBEAT_INTERVAL" ] && echo "  Heartbeat interval: ${HEARTBEAT_INTERVAL}s"
    [ -n "$STALE_THRESHOLD" ] && echo "  Stale threshold: ${STALE_THRESHOLD}s"
    [ -n "$POLL_INTERVAL" ] && echo "  Poll interval: ${POLL_INTERVAL}s"
fi

# Show media storage paths if set
if [ -n "$IMAGES_PATH" ] || [ -n "$VIDEOS_PATH" ]; then
    echo ""
    echo "Media Storage:"
    [ -n "$IMAGES_PATH" ] && echo "  Images path: $IMAGES_PATH"
    [ -n "$VIDEOS_PATH" ] && echo "  Videos path: $VIDEOS_PATH"
    echo "  Server URL: $SERVER_URL"
fi
echo ""

# Export environment variables
export MONGODB_URI="$MONGO_URI"
export MONGODB_DATABASE="$DB"
export SERVER_BASE_URL="$SERVER_URL"

[ -n "$HEARTBEAT_INTERVAL" ] && export WORKER_HEARTBEAT_INTERVAL="$HEARTBEAT_INTERVAL"
[ -n "$STALE_THRESHOLD" ] && export WORKER_STALE_THRESHOLD="$STALE_THRESHOLD"
[ -n "$POLL_INTERVAL" ] && export WORKER_POLL_INTERVAL="$POLL_INTERVAL"
[ -n "$IMAGES_PATH" ] && export MEDIA_IMAGES_PATH="$IMAGES_PATH"
[ -n "$VIDEOS_PATH" ] && export MEDIA_VIDEOS_PATH="$VIDEOS_PATH"

# Set log level
if [ -n "$VERBOSE" ]; then
    export LOG_LEVEL="DEBUG"
fi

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
echo "Starting worker..."
echo "Press Ctrl+C to stop"
echo ""

# Set PYTHONPATH to include project root and server directory
export PYTHONPATH="$PROJECT_ROOT:$PROJECT_ROOT/server:${PYTHONPATH:-}"

# Run the worker
python -m worker
