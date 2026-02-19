#!/usr/bin/env python3
"""
Cron Job Monitor and Dashboard
Provides real-time monitoring of cron job execution status
"""

import os
import json
import time
from datetime import datetime, timedelta
from pathlib import Path
import subprocess
import re

class CronMonitor:
    def __init__(self, cron_logs_dir="/app/cron_logs", config_file="/app/config/schedule_config.json"):
        self.cron_logs_dir = Path(cron_logs_dir)
        self.config_file = config_file
        self.cron_logs_dir.mkdir(exist_ok=True)
        
    def get_cron_status(self):
        """Get current status of all cron jobs"""
        status = {
            "last_updated": datetime.now().isoformat(),
            "jobs": []
        }
        
        # Read schedule configuration
        try:
            with open(self.config_file, 'r') as f:
                config = json.load(f)
        except Exception as e:
            status["error"] = f"Failed to read config: {str(e)}"
            return status
        
        # Check each job
        for job_key, job_config in config.items():
            job_status = {
                "name": job_key,
                "folder": job_config.get("folder", ""),
                "schedule": job_config.get("schedule", ""),
                "timezone": job_config.get("timezone", "UTC"),
                "last_run": None,
                "next_run": None,
                "status": "unknown",
                "log_file": f"{job_key}.log",
                "log_exists": False,
                "log_size": 0,
                "last_log_entry": None
            }
            
            # Check log file
            log_file = self.cron_logs_dir / f"{job_key}.log"
            if log_file.exists():
                job_status["log_exists"] = True
                job_status["log_size"] = log_file.stat().st_size
                
                # Read last few lines of log
                try:
                    with open(log_file, 'r') as f:
                        lines = f.readlines()
                        if lines:
                            job_status["last_log_entry"] = lines[-1].strip()
                            
                            # Try to extract last run time from log
                            for line in reversed(lines[-10:]):  # Check last 10 lines
                                if "Running Script_runner.py" in line:
                                    # Extract timestamp from log entry
                                    timestamp_match = re.search(r'\[(.*?)\]', line)
                                    if timestamp_match:
                                        job_status["last_run"] = timestamp_match.group(1)
                                        job_status["status"] = "completed"
                                    break
                except Exception as e:
                    job_status["last_log_entry"] = f"Error reading log: {str(e)}"
            
            # Calculate next run time (simplified)
            try:
                schedule_parts = job_config.get("schedule", "0 0 * * *").split()
                if len(schedule_parts) >= 2:
                    minute, hour = schedule_parts[0], schedule_parts[1]
                    if minute.isdigit() and hour.isdigit():
                        now = datetime.now()
                        next_run = now.replace(hour=int(hour), minute=int(minute), second=0, microsecond=0)
                        if next_run <= now:
                            next_run += timedelta(days=1)
                        job_status["next_run"] = next_run.isoformat()
            except Exception:
                pass
            
            status["jobs"].append(job_status)
        
        return status
    
    def get_cron_logs(self, job_name=None, lines=50):
        """Get cron logs for specific job or all jobs"""
        logs = {}
        
        if job_name:
            log_file = self.cron_logs_dir / f"{job_name}.log"
            if log_file.exists():
                with open(log_file, 'r') as f:
                    logs[job_name] = f.readlines()[-lines:]
        else:
            # Get all log files
            for log_file in self.cron_logs_dir.glob("*.log"):
                job_name = log_file.stem
                with open(log_file, 'r') as f:
                    logs[job_name] = f.readlines()[-lines:]
        
        return logs
    
    def get_system_cron_status(self):
        """Get system cron daemon status"""
        try:
            # Check if cron is running
            result = subprocess.run(['pgrep', 'cron'], capture_output=True, text=True)
            cron_running = result.returncode == 0
            
            # Get cron daemon info
            result = subprocess.run(['ps', 'aux'], capture_output=True, text=True)
            cron_processes = [line for line in result.stdout.split('\n') if 'cron' in line]
            
            # Check if we can access the script-runner container's cron file
            # Since we're in a separate container, we'll check if we can see the logs
            cron_file_exists = os.path.exists("/etc/cron.d/script-runner-cron")
            
            return {
                "cron_running": cron_running,
                "cron_processes": cron_processes,
                "cron_file_exists": cron_file_exists,
                "note": "Cron monitor runs in separate container from script-runner"
            }
        except Exception as e:
            return {"error": str(e)}

def main():
    monitor = CronMonitor()
    
    # Get status
    status = monitor.get_cron_status()
    system_status = monitor.get_system_cron_status()
    
    # Print status
    print("=== CRON JOB MONITOR ===")
    print(f"Last Updated: {status['last_updated']}")
    print(f"Cron Running: {system_status.get('cron_running', 'Unknown')}")
    print(f"Cron File Exists: {system_status.get('cron_file_exists', 'Unknown')}")
    print("\n=== JOB STATUS ===")
    
    for job in status['jobs']:
        print(f"\nJob: {job['name']}")
        print(f"  Schedule: {job['schedule']} ({job['timezone']})")
        print(f"  Status: {job['status']}")
        print(f"  Last Run: {job['last_run'] or 'Never'}")
        print(f"  Next Run: {job['next_run'] or 'Unknown'}")
        print(f"  Log File: {job['log_file']} ({'Exists' if job['log_exists'] else 'Missing'})")
        if job['log_size'] > 0:
            print(f"  Log Size: {job['log_size']} bytes")
        if job['last_log_entry']:
            print(f"  Last Entry: {job['last_log_entry'][:100]}...")

if __name__ == "__main__":
    main()
