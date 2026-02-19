#!/bin/bash

# Rebuild Docker and immediately run Indian-Scripts
# This script handles the complete workflow for testing Batch 1

set -e

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
CYAN='\033[0;36m'
NC='\033[0m'

log() {
    echo -e "${BLUE}[$(date '+%Y-%m-%d %H:%M:%S IST')]${NC} $1"
}

error() {
    echo -e "${RED}[ERROR]${NC} $1" >&2
}

success() {
    echo -e "${GREEN}[SUCCESS]${NC} $1"
}

info() {
    echo -e "${CYAN}[INFO]${NC} $1"
}

PROJECT_DIR="/root/bidsinfoglobal-main"
CONTAINER_NAME="bidsinfoglobal-app"

echo ""
echo "=========================================================================="
echo "  🚀 Rebuild Docker & Run Indian-Scripts (Batch 1)"
echo "=========================================================================="
echo ""

# Step 1: Stop existing containers
log "Step 1: Stopping existing containers..."
cd "$PROJECT_DIR"
docker-compose down --timeout 30 || true
success "Containers stopped"
echo ""

# Step 2: Clean up Docker resources
log "Step 2: Cleaning up Docker resources..."
docker system prune -f
success "Docker resources cleaned"
echo ""

# Step 3: Rebuild containers
log "Step 3: Rebuilding Docker containers..."
docker-compose build --no-cache
success "Containers rebuilt"
echo ""

# Step 4: Start containers
log "Step 4: Starting containers..."
docker-compose up -d
success "Containers started"
echo ""

# Step 5: Wait for containers to be ready
log "Step 5: Waiting for containers to be ready..."
sleep 10

# Check if container is running
if docker ps | grep -q "$CONTAINER_NAME"; then
    success "Container $CONTAINER_NAME is running"
else
    error "Container $CONTAINER_NAME is not running"
    log "Container status:"
    docker ps -a | grep "$CONTAINER_NAME" || echo "Container not found"
    exit 1
fi
echo ""

# Step 6: Verify Indian-Scripts folder in container
log "Step 6: Verifying Indian-Scripts in container..."
if docker exec "$CONTAINER_NAME" test -d /app/scripts/Indian-Scripts; then
    success "Indian-Scripts folder exists in container"
    info "Scripts found:"
    docker exec "$CONTAINER_NAME" ls -1 /app/scripts/Indian-Scripts/*.py 2>/dev/null | grep TD_ || echo "  No TD_*.py files found"
else
    error "Indian-Scripts folder not found in container"
    exit 1
fi
echo ""

# Step 7: Run Indian-Scripts using Script_runner
log "Step 7: Running Indian-Scripts (Batch 1 - 5 CPPP scripts)..."
echo ""
echo "=========================================================================="
echo "  📊 SCRIPT EXECUTION STARTING"
echo "=========================================================================="
echo ""

START_TIME=$(date +%s)

# Run the test script
docker exec "$CONTAINER_NAME" bash /app/test-sh/test_indian_scripts.sh

EXIT_CODE=$?
END_TIME=$(date +%s)
DURATION=$((END_TIME - START_TIME))
MINUTES=$((DURATION / 60))
SECONDS=$((DURATION % 60))

echo ""
echo "=========================================================================="
echo "  📈 EXECUTION SUMMARY"
echo "=========================================================================="
echo ""

if [ $EXIT_CODE -eq 0 ]; then
    success "All Indian-Scripts executed successfully! ✅"
else
    error "Indian-Scripts execution failed with exit code: $EXIT_CODE ❌"
fi

echo ""
info "Total execution time: ${MINUTES}m ${SECONDS}s"
echo ""

# Step 8: Show logs location
log "Step 8: Log files location..."
echo ""
info "Logs are available at:"
echo "  - Container logs: docker logs $CONTAINER_NAME"
echo "  - Cron logs: docker exec $CONTAINER_NAME ls -lh /app/cron_logs/\$(date +%Y-%m-%d)/"
echo "  - Script logs: docker exec $CONTAINER_NAME ls -lh /app/logs/"
echo ""

# Step 9: Quick log preview
log "Step 9: Quick log preview (last 20 lines)..."
echo ""
docker logs --tail=20 "$CONTAINER_NAME"
echo ""

# Step 10: Show next steps
echo "=========================================================================="
echo "  ✅ DEPLOYMENT COMPLETE"
echo "=========================================================================="
echo ""
success "Docker container rebuilt and Indian-Scripts tested successfully!"
echo ""
info "What's next?"
echo "  1. Check detailed logs: docker exec $CONTAINER_NAME cat /app/cron_logs/\$(date +%Y-%m-%d)/TD_*"
echo "  2. View container logs: docker logs -f $CONTAINER_NAME"
echo "  3. Access container shell: docker exec -it $CONTAINER_NAME bash"
echo "  4. Stop container: docker-compose down"
echo ""
info "Container will continue running and execute scheduled cron jobs"
info "according to schedule_config.json (default: 5:30 AM IST daily)"
echo ""
echo "=========================================================================="

exit $EXIT_CODE

