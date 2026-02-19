#!/usr/bin/env python3
"""
Cron Job API Server
Provides REST API endpoints for cron job monitoring
"""

from flask import Flask, jsonify, request
import json
import os
from datetime import datetime
from cron_monitor import CronMonitor

app = Flask(__name__)

# Initialize cron monitor
monitor = CronMonitor()

@app.route('/api/cron-status', methods=['GET'])
def get_cron_status():
    """Get current status of all cron jobs"""
    try:
        status = monitor.get_cron_status()
        system_status = monitor.get_system_cron_status()
        status['system_status'] = system_status
        return jsonify(status)
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/api/cron-logs/<job_name>', methods=['GET'])
def get_cron_logs(job_name):
    """Get logs for a specific cron job"""
    try:
        lines = request.args.get('lines', 50, type=int)
        logs = monitor.get_cron_logs(job_name, lines)
        return jsonify(logs)
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/api/cron-logs', methods=['GET'])
def get_all_cron_logs():
    """Get logs for all cron jobs"""
    try:
        lines = request.args.get('lines', 50, type=int)
        logs = monitor.get_cron_logs(None, lines)
        return jsonify(logs)
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/api/health', methods=['GET'])
def health_check():
    """Health check endpoint"""
    return jsonify({
        'status': 'healthy',
        'timestamp': datetime.now().isoformat(),
        'service': 'cron-monitor-api'
    })

@app.route('/', methods=['GET'])
def serve_dashboard():
    """Serve the HTML dashboard"""
    try:
        with open('/app/cron_dashboard.html', 'r') as f:
            return f.read(), 200, {'Content-Type': 'text/html'}
    except Exception as e:
        return f"Error loading dashboard: {str(e)}", 500

@app.route('/favicon.ico', methods=['GET'])
def favicon():
    """Serve a simple favicon to prevent 404 errors"""
    return '', 204  # No content response

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=8081, debug=True)
