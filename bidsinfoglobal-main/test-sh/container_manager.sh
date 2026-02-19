#!/bin/bash

# Container Management Script
# Interactive script for managing Docker containers

show_menu() {
    echo ""
    echo "🐳 Docker Container Manager"
    echo "=========================="
    echo "1. Start all containers"
    echo "2. Stop all containers"
    echo "3. Restart all containers"
    echo "4. Rebuild specific container"
    echo "5. View container status"
    echo "6. View container logs"
    echo "7. Clean up (remove stopped containers)"
    echo "8. Exit"
    echo ""
}

start_all() {
    echo "🚀 Starting all containers..."
    docker compose up -d
    echo "✅ All containers started!"
}

stop_all() {
    echo "⏹️  Stopping all containers..."
    docker compose down
    echo "✅ All containers stopped!"
}

restart_all() {
    echo "🔄 Restarting all containers..."
    docker compose restart
    echo "✅ All containers restarted!"
}

rebuild_specific() {
    echo ""
    echo "Available containers:"
    docker compose config --services | nl
    echo ""
    read -p "Enter container name to rebuild: " container_name
    
    if [ -z "$container_name" ]; then
        echo "❌ No container name provided"
        return
    fi
    
    echo "🔄 Rebuilding $container_name..."
    docker compose stop $container_name
    docker compose rm -f $container_name
    docker compose build $container_name
    docker compose up -d $container_name
    echo "✅ $container_name rebuilt and restarted!"
}

view_status() {
    echo "📊 Container Status:"
    echo "==================="
    docker compose ps
}

view_logs() {
    echo ""
    echo "Available containers:"
    docker compose config --services | nl
    echo ""
    read -p "Enter container name for logs (or 'all' for all containers): " container_name
    
    if [ -z "$container_name" ]; then
        echo "❌ No container name provided"
        return
    fi
    
    if [ "$container_name" = "all" ]; then
        echo "📋 Showing logs for all containers..."
        docker compose logs -f
    else
        echo "📋 Showing logs for $container_name..."
        docker compose logs -f $container_name
    fi
}

cleanup() {
    echo "🧹 Cleaning up stopped containers..."
    docker compose down --remove-orphans
    docker system prune -f
    echo "✅ Cleanup completed!"
}

# Main loop
while true; do
    show_menu
    read -p "Select an option (1-8): " choice
    
    case $choice in
        1) start_all ;;
        2) stop_all ;;
        3) restart_all ;;
        4) rebuild_specific ;;
        5) view_status ;;
        6) view_logs ;;
        7) cleanup ;;
        8) echo "👋 Goodbye!"; exit 0 ;;
        *) echo "❌ Invalid option. Please select 1-8." ;;
    esac
    
    echo ""
    read -p "Press Enter to continue..."
done
