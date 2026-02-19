#!/bin/bash

# Fresh Start Script - Complete Docker Cleanup and Restart
# This script will stop all containers, remove everything, prune Docker system, and start fresh

echo "🧹 Fresh Start - Complete Docker Cleanup and Restart"
echo "===================================================="
echo ""
echo "⚠️  WARNING: This will remove ALL Docker containers, images, volumes, and networks!"
echo "⚠️  Make sure you have backups of any important data!"
echo ""

# Confirmation prompt
read -p "Are you sure you want to proceed? (yes/no): " confirm
if [ "$confirm" != "yes" ]; then
    echo "❌ Operation cancelled by user"
    exit 0
fi

echo ""
echo "🛑 Step 1: Stopping all running containers..."
echo "============================================="
# Stop all running containers
docker stop $(docker ps -aq) 2>/dev/null || echo "No running containers to stop"

echo ""
echo "🗑️  Step 2: Removing all containers..."
echo "======================================"
# Remove all containers
docker rm $(docker ps -aq) 2>/dev/null || echo "No containers to remove"

echo ""
echo "📦 Step 3: Removing all images..."
echo "================================="
# Remove all images
docker rmi $(docker images -q) 2>/dev/null || echo "No images to remove"

echo ""
echo "🌐 Step 4: Removing all networks..."
echo "==================================="
# Remove all custom networks
docker network prune -f

echo ""
echo "💾 Step 5: Removing all volumes..."
echo "=================================="
# Remove all unused volumes
docker volume prune -f

echo ""
echo "🧹 Step 6: System cleanup..."
echo "==========================="
# Complete system cleanup
docker system prune -af --volumes

echo ""
echo "🔨 Step 7: Building fresh containers..."
echo "======================================="
# Build all containers from scratch
docker compose build --no-cache

echo ""
echo "🚀 Step 8: Starting fresh containers..."
echo "======================================="
# Start all services
docker compose up -d

echo ""
echo "📊 Step 9: Checking container status..."
echo "======================================="
# Wait a moment for containers to start
sleep 5

# Check status
docker compose ps

echo ""
echo "✅ Fresh start completed successfully!"
echo "======================================"
echo ""
echo "All containers have been:"
echo "- Stopped and removed"
echo "- Images rebuilt from scratch"
echo "- System cleaned and pruned"
echo "- Fresh containers started"
echo ""
echo "Available services:"
echo "- logs-api: http://localhost:8080"
echo "- cron-monitor: http://localhost:8081"
echo ""
echo "To view logs: docker compose logs -f"
echo "To stop all: docker compose down"
