#!/bin/bash

# Rebuild and Restart Specific Container
# Usage: ./rebuild_container.sh <container_name>
# Example: ./rebuild_container.sh script-runner

if [ $# -eq 0 ]; then
    echo "❌ Error: Please provide container name"
    echo ""
    echo "Usage: $0 <container_name>"
    echo ""
    echo "Available containers:"
    echo "- script-runner"
    echo "- logs-api"
    echo "- cron-monitor"
    echo ""
    echo "Example: $0 script-runner"
    exit 1
fi

CONTAINER_NAME=$1

echo "🔄 Rebuilding and restarting container: $CONTAINER_NAME"
echo "====================================================="

# Check if container exists in docker-compose.yml
if ! docker compose config --services | grep -q "^$CONTAINER_NAME$"; then
    echo "❌ Error: Container '$CONTAINER_NAME' not found in docker-compose.yml"
    echo ""
    echo "Available containers:"
    docker compose config --services
    exit 1
fi

# Stop the container
echo "⏹️  Stopping $CONTAINER_NAME..."
docker compose stop $CONTAINER_NAME

# Remove the container
echo "🗑️  Removing $CONTAINER_NAME..."
docker compose rm -f $CONTAINER_NAME

# Rebuild the container
echo "🔨 Rebuilding $CONTAINER_NAME..."
docker compose build $CONTAINER_NAME

# Start the container
echo "🚀 Starting $CONTAINER_NAME..."
docker compose up -d $CONTAINER_NAME

# Check status
echo ""
echo "📊 Container Status:"
echo "==================="
docker compose ps $CONTAINER_NAME

echo ""
echo "✅ $CONTAINER_NAME rebuilt and restarted successfully!"
echo ""
echo "To view logs: docker compose logs -f $CONTAINER_NAME"
