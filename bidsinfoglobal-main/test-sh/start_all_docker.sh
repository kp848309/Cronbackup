#!/bin/bash

# Start All Docker Compose Services
# This script starts all services defined in docker-compose.yml

echo "🚀 Starting all Docker Compose services..."
echo "=========================================="

# Check if docker-compose.yml exists
if [ ! -f "docker-compose.yml" ]; then
    echo "❌ Error: docker-compose.yml not found in current directory"
    echo "Please run this script from the project root directory"
    exit 1
fi

# Start all services
echo "📦 Starting all containers..."
docker compose up -d

# Check status
echo ""
echo "📊 Container Status:"
echo "==================="
docker compose ps

echo ""
echo "✅ All services started successfully!"
echo ""
echo "Available services:"
echo "- logs-api: http://localhost:8080"
echo "- cron-monitor: http://localhost:8081"
echo ""
echo "To view logs: docker compose logs -f"
echo "To stop all: docker compose down"
