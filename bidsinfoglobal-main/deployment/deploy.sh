#!/bin/bash

# BidsInfoGlobal Production Deployment Script
# Simple Docker container restart and rebuild

set -e

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m'

log() {
    echo -e "${BLUE}[$(date '+%Y-%m-%d %H:%M:%S')]${NC} $1"
}

error() {
    echo -e "${RED}[ERROR]${NC} $1" >&2
}

success() {
    echo -e "${GREEN}[SUCCESS]${NC} $1"
}

# Configuration
PROJECT_DIR="/root/bidsinfoglobal-main"
COMPOSE_FILE="docker-compose.yml"

# Function to pull latest changes
pull_changes() {
    # Get current branch name
    CURRENT_BRANCH=$(git rev-parse --abbrev-ref HEAD)
    log "Pulling latest changes from $CURRENT_BRANCH branch..."
    cd "$PROJECT_DIR"
    
    # Reset any local changes and pull
    git fetch origin
    git reset --hard origin/"$CURRENT_BRANCH"
    success "Latest changes pulled successfully from $CURRENT_BRANCH"
}

# Function to get current branch (for cron tests)
get_current_branch() {
    cd "$PROJECT_DIR"
    git rev-parse --abbrev-ref HEAD
}

# Function to restart containers
restart_containers() {
    log "Restarting Docker containers..."
    cd "$PROJECT_DIR"
    
    # Stop containers gracefully
    docker-compose down --timeout 30
    
    # Clean up old images
    docker system prune -f
    
    # Rebuild and start containers
    docker-compose up -d --build
    
    success "Containers restarted successfully"
}

# Function to wait for containers to be healthy
wait_for_containers() {
    log "Waiting for containers to be ready..."
    local max_attempts=30
    local attempt=1
    
    while [ $attempt -le $max_attempts ]; do
        log "Checking container health (attempt $attempt/$max_attempts)..."
        
        # Check if all containers are running
        if docker-compose ps | grep -q "Up"; then
            # Check if script-runner container is ready
            if docker exec script-runner echo "Container ready" > /dev/null 2>&1; then
                success "All containers are ready!"
                return 0
            fi
        fi
        
        log "Containers not ready yet, waiting 10 seconds..."
        sleep 10
        ((attempt++))
    done
    
    error "Containers failed to become ready after $max_attempts attempts"
    return 1
}

# Function to run cron tests with proper completion detection
run_cron_tests() {
    log "Running cron job tests..."
    
    # Wait for containers to be ready
    if ! wait_for_containers; then
        error "Failed to start containers properly"
        return 1
    fi
    
    # Get current branch name
    CURRENT_BRANCH=$(get_current_branch)
    
    # Run specific cron test based on branch
    if [[ "$CURRENT_BRANCH" == "kvm-2-server-config" ]]; then
        log "Starting India cron tests..."
        log "Cron tests will run in the background and complete independently..."
        
        # Execute the cron test in background and immediately disown it
        docker exec script-runner bash /app/test-sh/test_americans_cron.sh > /dev/null 2>&1 &
        CRON_PID=$!
        disown $CRON_PID 2>/dev/null || true
        log "India cron test started with PID: $CRON_PID (disowned from SSH session)"
        success "India cron tests initiated successfully"
        
    elif [[ "$CURRENT_BRANCH" == "kvm-4-server-config" ]]; then
        log "Starting Europe cron tests..."
        log "Cron tests will run in the background and complete independently..."
        
        # Execute the cron test in background and immediately disown it
        docker exec script-runner bash /app/test-sh/test_india_cron.sh > /dev/null 2>&1 &
        CRON_PID=$!
        disown $CRON_PID 2>/dev/null || true
        log "Europe cron test started with PID: $CRON_PID (disowned from SSH session)"                                                                        
        success "Europe cron tests initiated successfully"

    elif [[ "$CURRENT_BRANCH" == "dedicated-server-config" ]]; then
        log "Starting Dedicated cron tests..."
        log "Cron tests will run in the background and complete independently..."
        
        # Execute the cron test in background and immediately disown it
        docker exec script-runner bash /app/test-sh/test_india_cron.sh > /dev/null 2>&1 &
        CRON_PID=$!
        disown $CRON_PID 2>/dev/null || true
        log "Dedicated cron test started with PID: $CRON_PID (disowned from SSH session)"
        success "Dedicated cron tests initiated successfully"
        
    else
        log "Unknown branch: $CURRENT_BRANCH, skipping cron tests"
    fi
}

# Function to show cron test status (optional)
show_cron_status() {
    log "Checking if cron tests are running..."
    if docker exec script-runner pgrep -f "test_.*_cron.sh" > /dev/null 2>&1; then
        log "Cron tests are currently running in the background"
    else
        log "No cron tests currently running"
    fi
}

# Function to cleanup current date logs
cleanup_current_date_logs() {
    log "Cleaning up current date logs and cron_logs..."
    
    # Get current date in YYYY-MM-DD format
    CURRENT_DATE=$(date '+%Y-%m-%d')
    
    # Clean up cron_logs current date folder
    CRON_LOGS_DATE_DIR="$PROJECT_DIR/cron_logs/$CURRENT_DATE"
    if [ -d "$CRON_LOGS_DATE_DIR" ]; then
        log "Removing cron_logs date folder: $CRON_LOGS_DATE_DIR"
        rm -rf "$CRON_LOGS_DATE_DIR"
        success "Cron logs date folder removed: $CURRENT_DATE"
    else
        log "No cron_logs date folder found for: $CURRENT_DATE"
    fi
    
    # Clean up logs files with current date
    LOGS_DIR="$PROJECT_DIR/logs"
    if [ -d "$LOGS_DIR" ]; then
        log "Removing log files with current date: $CURRENT_DATE"
        # Find and remove log files containing current date
        find "$LOGS_DIR" -name "*$CURRENT_DATE*.log" -type f -delete
        success "Log files with current date removed: $CURRENT_DATE"
    else
        log "No logs directory found"
    fi
    
    # Clean up jsonfile files with current date (optional - uncomment if needed)
    # JSONFILE_DIR="$PROJECT_DIR/jsonfile"
    # if [ -d "$JSONFILE_DIR" ]; then
    #     log "Removing jsonfile files with current date: $CURRENT_DATE"
    #     find "$JSONFILE_DIR" -name "*$CURRENT_DATE*" -type f -delete
    #     success "Jsonfile files with current date removed: $CURRENT_DATE"
    # fi
}

# Function to check status
check_status() {
    log "Checking deployment status..."
    echo "=== Container Status ==="
    docker-compose ps
    echo ""
    echo "=== Cron Test Status ==="
    show_cron_status
    echo ""
    echo "=== Recent Logs ==="
    docker-compose logs --tail=10
}

# Main deployment function
main() {
    log "Starting production deployment..."
    
    # Step 1: Pull latest changes
    if ! pull_changes; then
        error "Failed to pull latest changes"
        exit 1
    fi
    
    # Step 2: Restart containers
    if ! restart_containers; then
        error "Failed to restart containers"
        exit 1
    fi
    
    # Step 3: Run cron tests
    if ! run_cron_tests; then
        error "Cron tests failed"
        exit 1
    fi
    
    # Step 4: Cleanup current date logs
    # cleanup_current_date_logs
    
    # Step 5: Check final status
    check_status
    
    success "Production deployment completed successfully!"
    log "All operations completed successfully. GitHub Actions job will now finish."
}

# Run main function
main "$@"
