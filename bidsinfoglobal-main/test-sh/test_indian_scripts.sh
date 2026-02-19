#!/bin/bash

echo "=========================================================================="
echo "Testing Indian-Scripts (Standardized Batch 1 - 5 CPPP Scripts)"
echo "=========================================================================="
echo "Current time: $(date)"
echo "Current directory: $(pwd)"
echo "Python path: $PYTHONPATH"

# Test if the script exists
SCRIPT_PATH="/app/scripts/Script_runner.py"
TARGET_FOLDER="/app/scripts/Indian-Scripts"

echo ""
echo "Checking if Script_runner exists: $SCRIPT_PATH"
if [ -f "$SCRIPT_PATH" ]; then
    echo "✅ Script_runner exists"
else
    echo "❌ Script_runner not found"
    exit 1
fi

echo ""
echo "Checking if Indian-Scripts folder exists: $TARGET_FOLDER"
if [ -d "$TARGET_FOLDER" ]; then
    echo "✅ Indian-Scripts folder exists"
    echo ""
    echo "Scripts in Indian-Scripts folder:"
    ls -lh "$TARGET_FOLDER"/*.py 2>/dev/null | awk '{print "  -", $9, "(" $5 ")"}'
    echo ""
    echo "Total Python scripts: $(ls -1 $TARGET_FOLDER/*.py 2>/dev/null | wc -l)"
else
    echo "❌ Indian-Scripts folder not found"
    exit 1
fi

echo ""
echo "=========================================================================="
echo "Running Indian-Scripts (Batch 1: 5 CPPP Scripts)"
echo "=========================================================================="
echo "Command: /usr/local/bin/python $SCRIPT_PATH $TARGET_FOLDER"
echo ""

# Run the script without timeout to complete all scripts
START_TIME=$(date +%s)
/usr/local/bin/python "$SCRIPT_PATH" "$TARGET_FOLDER" 2>&1

EXIT_CODE=$?
END_TIME=$(date +%s)
DURATION=$((END_TIME - START_TIME))

echo ""
echo "=========================================================================="
echo "Test Results"
echo "=========================================================================="
echo "Script exit code: $EXIT_CODE"
echo "Duration: $DURATION seconds"

if [ $EXIT_CODE -eq 0 ]; then
    echo "✅ All Indian-Scripts completed successfully"
else
    echo "❌ Script failed with exit code: $EXIT_CODE"
fi

echo ""
echo "Test completed at: $(date)"
echo "=========================================================================="

