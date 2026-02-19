#!/bin/bash

# Exit on error
set -e

# Go to the script directory
cd "$(dirname "$0")"

# Create virtual environment if it doesn't exist
if [ ! -d ".venv" ]; then
  python3 -m venv .venv
fi

# Activate the virtual environment
source .venv/bin/activate

# Upgrade pip and install requirements
pip install --upgrade pip
pip install -r requirements.txt

# Run the FastAPI app (logs API)
export LOGS_BASE=${LOGS_BASE:-../cron_logs}
export LOGS_API_KEY=${LOGS_API_KEY:-bids-logs-2025-docker}
uvicorn main:app --host 0.0.0.0 --port 8000 --reload 