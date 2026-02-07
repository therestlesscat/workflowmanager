#!/bin/bash
#
# create_showcase.sh
# 
# Builds a showcase repository from selected paths with full git history
# and pushes to a remote repository.
#
# Usage: ./create_showcase.sh [--dry-run]
#
# Options:
#   --dry-run    Build the showcase but don't push to remote
#

set -e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
CONFIG_FILE="$SCRIPT_DIR/showcase.yaml"
DRY_RUN=false

# Parse arguments
while [[ $# -gt 0 ]]; do
    case $1 in
        --dry-run)
            DRY_RUN=true
            shift
            ;;
        *)
            echo "Unknown option: $1"
            echo "Usage: ./create_showcase.sh [--dry-run]"
            exit 1
            ;;
    esac
done

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

log_info() {
    echo -e "${BLUE}[INFO]${NC} $1"
}

log_success() {
    echo -e "${GREEN}[SUCCESS]${NC} $1"
}

log_warning() {
    echo -e "${YELLOW}[WARNING]${NC} $1"
}

log_error() {
    echo -e "${RED}[ERROR]${NC} $1"
}

# Check dependencies
check_dependencies() {
    log_info "Checking dependencies..."
    
    if ! command -v git-filter-repo &> /dev/null; then
        log_error "git-filter-repo is not installed."
        echo "Install with: pip install git-filter-repo"
        echo "Or: brew install git-filter-repo"
        exit 1
    fi
    
    if ! command -v yq &> /dev/null; then
        log_error "yq is not installed (needed to parse YAML config)."
        echo "Install with: brew install yq"
        exit 1
    fi
    
    if ! command -v git &> /dev/null; then
        log_error "git is not installed."
        exit 1
    fi
    
    log_success "All dependencies found."
}

# Parse YAML config
parse_config() {
    log_info "Parsing config from $CONFIG_FILE..."
    
    if [[ ! -f "$CONFIG_FILE" ]]; then
        log_error "Config file not found: $CONFIG_FILE"
        exit 1
    fi
    
    REMOTE=$(yq '.showcase.remote' "$CONFIG_FILE")
    BRANCH=$(yq '.showcase.branch // "main"' "$CONFIG_FILE")
    SOURCE_BRANCH=$(yq '.showcase.source_branch // "main"' "$CONFIG_FILE")
    
    if [[ "$REMOTE" == "null" || -z "$REMOTE" ]]; then
        log_error "Remote URL not configured in showcase.yaml"
        exit 1
    fi
    
    # Parse include paths into array
    INCLUDE_PATHS=()
    while IFS= read -r path; do
        if [[ -n "$path" && "$path" != "null" ]]; then
            INCLUDE_PATHS+=("$path")
        fi
    done < <(yq '.showcase.include[]' "$CONFIG_FILE" 2>/dev/null)
    
    if [[ ${#INCLUDE_PATHS[@]} -eq 0 ]]; then
        log_error "No include paths configured in showcase.yaml"
        exit 1
    fi
    
    # Parse exclude paths into array
    EXCLUDE_PATHS=()
    while IFS= read -r path; do
        if [[ -n "$path" && "$path" != "null" ]]; then
            EXCLUDE_PATHS+=("$path")
        fi
    done < <(yq '.showcase.exclude[]' "$CONFIG_FILE" 2>/dev/null)
    
    # Parse remap rules
    REMAP_FROM=()
    REMAP_TO=()
    remap_count=$(yq '.showcase.remap | length' "$CONFIG_FILE" 2>/dev/null)
    if [[ "$remap_count" != "null" && "$remap_count" -gt 0 ]]; then
        for ((i=0; i<remap_count; i++)); do
            from=$(yq ".showcase.remap[$i].from" "$CONFIG_FILE")
            to=$(yq ".showcase.remap[$i].to" "$CONFIG_FILE")
            if [[ "$from" != "null" && "$to" != "null" ]]; then
                REMAP_FROM+=("$from")
                REMAP_TO+=("$to")
            fi
        done
    fi
    
    log_success "Config parsed successfully."
    log_info "Remote: $REMOTE"
    log_info "Branch: $BRANCH"
    log_info "Source branch: $SOURCE_BRANCH"
    log_info "Include paths: ${INCLUDE_PATHS[*]}"
    if [[ ${#EXCLUDE_PATHS[@]} -gt 0 ]]; then
        log_info "Exclude paths: ${EXCLUDE_PATHS[*]}"
    fi
    if [[ ${#REMAP_FROM[@]} -gt 0 ]]; then
        for ((i=0; i<${#REMAP_FROM[@]}; i++)); do
            log_info "Remap: ${REMAP_FROM[$i]} -> ${REMAP_TO[$i]}"
        done
    fi
}

# Validate that include paths exist in the source repo
validate_paths() {
    log_info "Validating include paths..."
    
    local missing_paths=()
    
    for path in "${INCLUDE_PATHS[@]}"; do
        # Convert pattern to actual path for checking
        local check_path="$path"
        if [[ "$path" == *'/**' ]]; then
            check_path="${path%/**}"
        elif [[ "$path" == *'/*' ]]; then
            check_path="${path%/*}"
        fi
        
        # Check if path exists in source repo
        if [[ ! -e "$SCRIPT_DIR/$check_path" ]]; then
            missing_paths+=("$path")
        fi
    done
    
    if [[ ${#missing_paths[@]} -gt 0 ]]; then
        echo ""
        for path in "${missing_paths[@]}"; do
            if [[ "$DRY_RUN" == true ]]; then
                log_warning "Path does not exist: $path"
            else
                log_error "Path does not exist: $path"
            fi
        done
        echo ""
        
        if [[ "$DRY_RUN" == true ]]; then
            log_warning "Some paths are missing. Fix showcase.yaml before running without --dry-run."
        else
            log_error "Aborting: Some include paths do not exist in the source repository."
            log_info "Run with --dry-run to see warnings instead of errors."
            exit 1
        fi
    else
        log_success "All include paths validated."
    fi
}

# Create temp directory with cleanup trap
TEMP_DIR=""
cleanup() {
    if [[ -n "$TEMP_DIR" && -d "$TEMP_DIR" ]]; then
        log_info "Cleaning up temp directory..."
        rm -rf "$TEMP_DIR"
        log_success "Cleanup complete."
    fi
}
trap cleanup EXIT INT TERM

create_temp_dir() {
    TEMP_DIR=$(mktemp -d)
    log_info "Created temp directory: $TEMP_DIR"
}

# Clone the source repo
clone_repo() {
    log_info "Cloning source repository..."
    git clone --no-local --branch "$SOURCE_BRANCH" "$SCRIPT_DIR" "$TEMP_DIR/showcase"
    cd "$TEMP_DIR/showcase"
    log_success "Repository cloned."
}

# Run git-filter-repo
filter_repo() {
    log_info "Filtering repository to include only specified paths..."
    
    cd "$TEMP_DIR/showcase"
    
    # Build filter-repo arguments
    # We need to handle three types of patterns:
    #   - "folder/**" -> recursive, include everything under folder
    #   - "folder/*"  -> shallow, only files directly in folder (no subdirs)
    #   - "file.txt"  -> single file
    
    FILTER_ARGS=()
    SHALLOW_PATTERNS=()
    
    for path in "${INCLUDE_PATHS[@]}"; do
        if [[ "$path" == *'/**' ]]; then
            # Recursive pattern (folder/**) - include folder and all subdirs
            folder="${path%/**}/"
            FILTER_ARGS+=("--path" "$folder")
        elif [[ "$path" == *'/*' ]]; then
            # Shallow pattern (folder/*) - we'll handle after initial filter
            # First include the folder recursively, then we'll prune subdirs
            folder="${path%/*}/"
            FILTER_ARGS+=("--path" "$folder")
            SHALLOW_PATTERNS+=("$folder")
        else
            # Single file (e.g., README.md)
            FILTER_ARGS+=("--path" "$path")
        fi
    done
    
    # Run filter-repo for includes
    log_info "Running git-filter-repo with paths: ${INCLUDE_PATHS[*]}"
    git-filter-repo "${FILTER_ARGS[@]}" --force
    
    # Handle shallow patterns - remove subdirectories, keep only direct files
    if [[ ${#SHALLOW_PATTERNS[@]} -gt 0 ]]; then
        log_info "Applying shallow filters (removing subdirectories)..."
        
        # Build exclusion patterns for subdirectories of shallow folders
        EXCLUDE_ARGS=("--invert-paths")
        for folder in "${SHALLOW_PATTERNS[@]}"; do
            # Exclude anything that has another / after the folder
            # e.g., for "backend/" exclude "backend/*/*" (subdirs)
            EXCLUDE_ARGS+=("--path-glob" "${folder}*/*")
        done
        git-filter-repo "${EXCLUDE_ARGS[@]}" --force
    fi
    
    # Handle excludes if any
    if [[ ${#EXCLUDE_PATHS[@]} -gt 0 ]]; then
        log_info "Applying exclusions..."
        EXCLUDE_ARGS=("--invert-paths")
        for path in "${EXCLUDE_PATHS[@]}"; do
            EXCLUDE_ARGS+=("--path-glob" "$path")
        done
        git-filter-repo "${EXCLUDE_ARGS[@]}" --force
    fi
    
    # Handle remaps if any
    if [[ ${#REMAP_FROM[@]} -gt 0 ]]; then
        log_info "Applying path remaps..."
        REMAP_ARGS=()
        for ((i=0; i<${#REMAP_FROM[@]}; i++)); do
            REMAP_ARGS+=("--path-rename" "${REMAP_FROM[$i]}:${REMAP_TO[$i]}")
        done
        git-filter-repo "${REMAP_ARGS[@]}" --force
    fi
    
    log_success "Repository filtered successfully."
    
    # Show stats
    commit_count=$(git rev-list --count HEAD 2>/dev/null || echo "0")
    log_info "Showcase repository has $commit_count commits."
}

# Push to remote
push_to_remote() {
    cd "$TEMP_DIR/showcase"
    
    if [[ "$DRY_RUN" == true ]]; then
        log_warning "Dry run mode - skipping push to remote."
        log_info "Would push to: $REMOTE (branch: $BRANCH)"
        
        # Show what would be pushed
        echo ""
        log_info "Files in showcase:"
        find . -type f -not -path './.git/*' | head -20
        file_count=$(find . -type f -not -path './.git/*' | wc -l | tr -d ' ')
        if [[ $file_count -gt 20 ]]; then
            echo "  ... and $((file_count - 20)) more files"
        fi
        return
    fi
    
    log_info "Pushing to remote: $REMOTE (branch: $BRANCH)..."
    
    # Add remote and force push
    git remote add showcase "$REMOTE"
    git branch -M "$BRANCH"
    git push --force showcase "$BRANCH"
    
    log_success "Pushed to remote successfully!"
}

# Main
main() {
    echo ""
    echo "=========================================="
    echo "  Showcase Repository Builder"
    echo "=========================================="
    echo ""
    
    if [[ "$DRY_RUN" == true ]]; then
        log_warning "Running in DRY RUN mode - no changes will be pushed."
        echo ""
    fi
    
    check_dependencies
    parse_config
    validate_paths
    create_temp_dir
    clone_repo
    filter_repo
    push_to_remote
    
    echo ""
    log_success "Showcase build complete!"
    
    if [[ "$DRY_RUN" != true ]]; then
        # Extract repo URL for display
        if [[ "$REMOTE" == git@github.com:* ]]; then
            REPO_PATH="${REMOTE#git@github.com:}"
            REPO_PATH="${REPO_PATH%.git}"
            echo ""
            log_info "View at: https://github.com/$REPO_PATH"
        fi
    fi
}

main "$@"
