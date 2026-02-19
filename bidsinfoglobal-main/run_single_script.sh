#!/bin/bash
# Simple script runner for individual scripts
# Usage: ./run_single_script.sh <script_path>
# Example: ./run_single_script.sh scripts/INDIA-main/TD_Andaman&Nicobar_Tenders.py

set -e

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

# Check if script path is provided
if [ -z "$1" ]; then
    echo -e "${RED}❌ Error: No script path provided${NC}"
    echo -e "${YELLOW}Usage: $0 <script_path>${NC}"
    echo -e "${YELLOW}Example: $0 scripts/INDIA-main/TD_Andaman\\&Nicobar_Tenders.py${NC}"
    exit 1
fi

SCRIPT_PATH="$1"
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

# Check if script exists
if [ ! -f "$SCRIPT_PATH" ]; then
    echo -e "${RED}❌ Error: Script not found at $SCRIPT_PATH${NC}"
    exit 1
fi

SCRIPT_NAME=$(basename "$SCRIPT_PATH" .py)

# Create required directories
echo -e "${BLUE}📁 Creating required directories...${NC}"
mkdir -p logs
mkdir -p jsonfile
mkdir -p cron_logs/$(date +%Y-%m-%d)

# Set environment variables
export TMP_DIR="$SCRIPT_DIR/jsonfile"
export LOG_PATH="$SCRIPT_DIR/logs"
export PYTHONWARNINGS="ignore::UserWarning"
export PYTHONUNBUFFERED=1

# Get log file path
DATE_FOLDER=$(date +%Y-%m-%d)
TIMESTAMP=$(date +%Y-%m-%d-%H-%M-%S)
LOG_FILE="$SCRIPT_DIR/cron_logs/$DATE_FOLDER/${SCRIPT_NAME}_${TIMESTAMP}.log"

echo -e "${GREEN}🚀 Starting script: $SCRIPT_NAME${NC}"
echo -e "${BLUE}📝 Log file: $LOG_FILE${NC}"
echo -e "${BLUE}📂 JSON output: $TMP_DIR${NC}"
echo -e "${BLUE}📋 Application logs: $LOG_PATH${NC}"
echo ""

# Run the script with logging
{
    echo ""
    echo "[$(date '+%Y-%m-%d %H:%M:%S')] 🚀 Starting $SCRIPT_NAME"
    echo "============================================================"
    
    python3 "$SCRIPT_PATH" 2>&1
    
    EXIT_CODE=$?
    
    echo "[$(date '+%Y-%m-%d %H:%M:%S')] ✅ Finished $SCRIPT_NAME (Exit Code: $EXIT_CODE)"
    echo "============================================================"
    echo ""
} | tee "$LOG_FILE"

# Print summary
echo ""
if [ $EXIT_CODE -eq 0 ]; then
    echo -e "${GREEN}✅ Script completed successfully!${NC}"
else
    echo -e "${RED}❌ Script failed with exit code: $EXIT_CODE${NC}"
fi

echo -e "${BLUE}📝 Full log saved to: $LOG_FILE${NC}"
echo -e "${BLUE}📂 Check JSON output in: $TMP_DIR${NC}"
echo -e "${BLUE}📋 Check application logs in: $LOG_PATH${NC}"

exit $EXIT_CODE

