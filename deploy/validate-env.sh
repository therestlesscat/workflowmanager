#!/bin/bash
# Validate deploy/.env includes all keys required by backend server and
# virtual server env templates.

set -e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT_DIR="$(cd "$SCRIPT_DIR/.." && pwd)"

RED='\033[0;31m'
GREEN='\033[0;32m'
BLUE='\033[0;34m'
NC='\033[0m'

log_info() { echo -e "${BLUE}[INFO]${NC} $1"; }
log_success() { echo -e "${GREEN}[SUCCESS]${NC} $1"; }
log_error() { echo -e "${RED}[ERROR]${NC} $1"; }

DEPLOY_ENV_FILE="${1:-$SCRIPT_DIR/.env}"

# Keys intentionally excluded from deploy/.env validation because they are set
# directly in docker-compose and/or Dockerfiles.
IGNORED_KEYS=(
    "LOG_DIR"
    "MEDIA_BASE_PATH"
    "MONGODB_URI"
)

collect_env_keys() {
    local env_file=$1
    grep -E '^[[:space:]]*[A-Za-z_][A-Za-z0-9_]*[[:space:]]*=' "$env_file" \
        | sed -E 's/^[[:space:]]*([A-Za-z_][A-Za-z0-9_]*)[[:space:]]*=.*$/\1/'
}

resolve_env_template() {
    local service_dir=$1
    if [ -f "$service_dir/.env.sample" ]; then
        echo "$service_dir/.env.sample"
        return 0
    fi
    if [ -f "$service_dir/.env.example" ]; then
        echo "$service_dir/.env.example"
        return 0
    fi
    return 1
}

main() {
    if [ ! -f "$DEPLOY_ENV_FILE" ]; then
        log_error "Env file not found: $DEPLOY_ENV_FILE"
        exit 1
    fi

    local server_template
    local virtual_template
    local required_keys
    local missing_keys=()

    server_template=$(resolve_env_template "$ROOT_DIR/backend/server") || {
        log_error "Missing server template (.env.sample or .env.example)"
        exit 1
    }

    virtual_template=$(resolve_env_template "$ROOT_DIR/backend/virtual_server") || {
        log_error "Missing virtual_server template (.env.sample or .env.example)"
        exit 1
    }

    required_keys=$( {
        collect_env_keys "$server_template"
        collect_env_keys "$virtual_template"
    } | sort -u )

    while IFS= read -r key; do
        [ -z "$key" ] && continue

        local ignored=false
        for ignored_key in "${IGNORED_KEYS[@]}"; do
            if [ "$key" = "$ignored_key" ]; then
                ignored=true
                break
            fi
        done
        if [ "$ignored" = true ]; then
            continue
        fi

        if ! grep -Eq "^[[:space:]]*${key}[[:space:]]*=" "$DEPLOY_ENV_FILE"; then
            missing_keys+=("$key")
        fi
    done <<< "$required_keys"

    if [ ${#missing_keys[@]} -gt 0 ]; then
        log_error "Missing variables in $DEPLOY_ENV_FILE:"
        for key in "${missing_keys[@]}"; do
            echo "  - $key"
        done
        log_info "Templates checked: $server_template, $virtual_template"
        exit 1
    fi

    log_success "Env validation passed: $DEPLOY_ENV_FILE"
}

main
