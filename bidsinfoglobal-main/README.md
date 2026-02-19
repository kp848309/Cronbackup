# BidsInfoGlobal Scripts - Development Setup

Simple development environment with automatic file watching and script execution.

## 🚀 Quick Start

### 1. Start Development Mode
```bash
docker-compose up -d
```

This will:
- Build the Docker image with watchfile support
- Start the script runner in watchfile mode
- Monitor all Python files in `./scripts/` directory
- Automatically restart scripts when changes are detected

### 2. View Logs
```bash
# Follow logs in real-time
docker-compose logs -f script-runner

# View recent logs
docker-compose logs script-runner
```

### 3. Make Code Changes
Edit any Python file in the `./scripts/` directory. Watchfile will automatically detect changes and restart the scripts.

## 🛠️ Manual Script Execution

You can also run specific scripts manually:

```bash
# Run specific region scripts
docker exec script-runner /app/entrypoint.sh india
docker exec script-runner /app/entrypoint.sh europe
docker exec script-runner /app/entrypoint.sh mfa

# Run all scripts
docker exec script-runner /app/entrypoint.sh all
```

## 📁 Available Script Regions

- `india` - INDIA-main scripts
- `mfa` - MFA scripts  
- `middle-east` - Middle East scripts
- `europe` - Europe scripts
- `cis` - CIS scripts
- `aus-nz` - Australia & New Zealand scripts
- `asia` - Asia scripts
- `american` - American scripts
- `africa` - Africa scripts
- `all` - All script regions

## 🔍 Development Features

### Watchfile Functionality
- **Automatic file detection**: Monitors all Python files in `/app/scripts`
- **Real-time restart**: Automatically restarts scripts when changes are detected
- **Smart ignoring**: Ignores log files, cache files, and temporary files
- **Live development**: No need to rebuild containers for code changes

### Docker Optimization
- **Requirements caching**: Dependencies are cached between builds
- **Volume mounting**: Source code is mounted for live changes
- **Health checks**: Container health monitoring

## 📊 Logs and Monitoring

### Container Logs
```bash
# Follow logs in real-time
docker-compose logs -f script-runner

# View recent logs
docker-compose logs script-runner
```

### Application Logs
- **Script logs**: Mounted to `./cron_logs/` directory
- **Script-specific logs**: `./cron_logs/{folder_name}.log`
- **Real-time monitoring**: Watch logs as scripts execute

## 🔧 Configuration

### Environment Variables
- `WATCH_MODE=true`: Enables watchfile functionality
- `DEVELOPMENT_MODE=true`: Enables development features
- `PYTHONUNBUFFERED=1`: Ensures Python output is not buffered

### Volume Mounts
- `./scripts:/app/scripts` - Source code (live changes)
- `./entrypoint.sh:/app/entrypoint.sh` - Entrypoint script
- `./requirements.txt:/app/requirements.txt` - Dependencies
- `./cron_logs:/app/cron_logs` - Log files
- `./logs:/app/logs` - Application logs
- `./jsonfile:/app/jsonfile` - Data files

## 🚀 Workflow

import sys
import os

sys.path.append(os.path.abspath(os.path.join(os.path.dirname(**file**), "..")))

Modify `script_runner.py` to include the correct paths based on your OS:


### Daily Development
1. **Start services**: `docker-compose up -d`
2. **Follow logs**: `docker-compose logs -f script-runner`
3. **Make changes**: Edit files in `./scripts/` directory
4. **Watch auto-restart**: Scripts restart automatically
5. **Test manually**: `docker exec script-runner /app/entrypoint.sh india`

### Testing Specific Regions
```bash
# Test India scripts
docker exec script-runner /app/entrypoint.sh india

# Test all regions
docker exec script-runner /app/entrypoint.sh all

# Monitor logs
docker-compose logs -f script-runner
```

## 🛑 Stopping Development

```bash
# Stop all services
docker-compose down

# Stop and remove volumes
docker-compose down -v
```

## 🔍 Troubleshooting

### Common Issues

1. **Watchfile not working**
   ```bash
   # Check if watchfile is installed
   docker exec script-runner pip list | grep watchfile
   
   # Rebuild if needed
   docker-compose build --no-cache
   docker-compose up -d
   ```

2. **Container not starting**
   ```bash
   # Check logs
   docker-compose logs script-runner
   
   # Check status
   docker-compose ps
   ```

3. **Scripts not executing**
   ```bash
   # Test manual execution
   docker exec script-runner /app/entrypoint.sh india
   
   # Check container shell
   docker exec -it script-runner bash
   ```

### Debug Mode
```bash
# Access container shell
docker exec -it script-runner bash

# Check processes
ps aux | grep watchfile

# Test watchfile manually
watchfile "echo 'Change detected'" /app/scripts
```

## 📚 Additional Resources

- **Watchfile Documentation**: https://github.com/samuelcolvin/watchfile
- **Docker Compose**: https://docs.docker.com/compose/

## 🎯 Benefits

1. **Simple setup**: Just `docker-compose up -d`
2. **Live development**: Code changes detected automatically
3. **No rebuilding**: Edit files and see changes immediately
4. **Easy monitoring**: Follow logs in real-time
5. **Flexible execution**: Run specific regions or all scripts
6. **Clean environment**: Focused on development only

The setup provides a modern, efficient development experience with automatic file watching and script execution.
