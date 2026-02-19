#!/bin/bash

# Test script for cleanup functionality - Local version
# This script tests the cleanup process locally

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

success() {
    echo -e "${GREEN}[SUCCESS]${NC} $1"
}

# Configuration - Use local path
PROJECT_DIR="/Volumes/CodeDrive/bidsinfoglobal/bidsinfoglobal-main"

# Function to cleanup current date logs (same as in deploy.sh)
cleanup_current_date_logs() {
    log "Cleaning up current date logs and cron_logs..."
    
    # Get current date in YYYY-MM-DD format
    CURRENT_DATE=$(date '+%Y-%m-%d')
    
    # Clean up cron_logs current date folder
    CRON_LOGS_DATE_DIR="$PROJECT_DIR/cron_logs/$CURRENT_DATE"
    if [ -d "$CRON_LOGS_DATE_DIR" ]; then
        log "Removing cron_logs date folder: $CRON_LOGS_DATE_DIR"
        log "Contents before deletion:"
        ls -la "$CRON_LOGS_DATE_DIR" | head -5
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
        FILES_TO_DELETE=$(find "$LOGS_DIR" -name "*$CURRENT_DATE*.log" -type f)
        if [ -n "$FILES_TO_DELETE" ]; then
            log "Files to be deleted:"
            echo "$FILES_TO_DELETE"
            find "$LOGS_DIR" -name "*$CURRENT_DATE*.log" -type f -delete
            success "Log files with current date removed: $CURRENT_DATE"
        else
            log "No log files found with current date: $CURRENT_DATE"
        fi
    else
        log "No logs directory found"
    fi
}

# Run the cleanup
cleanup_current_date_logs

success "Cleanup test completed successfully!"