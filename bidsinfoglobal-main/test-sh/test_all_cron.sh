#!/bin/bash

echo "=========================================="
echo "Testing All Cron Executions"
echo "=========================================="
echo "Current time: $(date)"
echo "Current directory: $(pwd)"
echo "Python path: $PYTHONPATH"
echo ""

# Get the directory where this script is located
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

echo "Script directory: $SCRIPT_DIR"
echo ""

# Test Europe
echo "=========================================="
echo "Testing Europe Cron Execution"
echo "=========================================="
bash "$SCRIPT_DIR/test_europe_cron.sh"
EUROPE_EXIT_CODE=$?

echo ""
echo "=========================================="
echo "Testing India Cron Execution"
echo "=========================================="
bash "$SCRIPT_DIR/test_india_cron.sh"
INDIA_EXIT_CODE=$?

echo ""
echo "=========================================="
echo "Test Summary"
echo "=========================================="
echo "Europe test exit code: $EUROPE_EXIT_CODE"
echo "India test exit code: $INDIA_EXIT_CODE"

if [ $EUROPE_EXIT_CODE -eq 0 ] && [ $INDIA_EXIT_CODE -eq 0 ]; then
    echo "✅ All tests completed successfully"
    exit 0
elif [ $EUROPE_EXIT_CODE -eq 0 ]; then
    echo "⚠️  Europe test passed, India test failed"
    exit $INDIA_EXIT_CODE
elif [ $INDIA_EXIT_CODE -eq 0 ]; then
    echo "⚠️  India test passed, Europe test failed"
    exit $EUROPE_EXIT_CODE
else
    echo "❌ Both tests failed"
    exit 1
fi
