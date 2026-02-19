#!/bin/bash

echo "Testing American cron execution..."
echo "Current time: $(date)"
echo "Current directory: $(pwd)"
echo "Python path: $PYTHONPATH"

# Test if the script exists
SCRIPT_PATH="/app/scripts/Script_runner.py"
TARGET_FOLDER="/app/scripts/American"

echo "Checking if script exists: $SCRIPT_PATH"
if [ -f "$SCRIPT_PATH" ]; then
    echo "✅ Script exists"
else
    echo "❌ Script not found"
    exit 1
fi

echo "Checking if target folder exists: $TARGET_FOLDER"
if [ -d "$TARGET_FOLDER" ]; then
    echo "✅ Target folder exists"
    echo "Files in target folder:"
    ls -la "$TARGET_FOLDER" | head -10
else
    echo "❌ Target folder not found"
    exit 1
fi

echo "Running American script..."
echo "Command: /usr/local/bin/python $SCRIPT_PATH $TARGET_FOLDER"

# Run the script with timeout
timeout 60 /usr/local/bin/python "$SCRIPT_PATH" "$TARGET_FOLDER" 2>&1

EXIT_CODE=$?
echo "Script exit code: $EXIT_CODE"

if [ $EXIT_CODE -eq 0 ]; then
    echo "✅ Script completed successfully"
elif [ $EXIT_CODE -eq 124 ]; then
    echo "⏰ Script timed out after 60 seconds"
else
    echo "❌ Script failed with exit code: $EXIT_CODE"
fi

echo "Test completed at: $(date)"
