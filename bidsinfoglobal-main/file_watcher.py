#!/usr/bin/env python3
"""
Simple file watcher using watchdog to monitor Python files and restart scripts
"""

import os
import sys
import time
import subprocess
from watchdog.observers import Observer
from watchdog.events import FileSystemEventHandler

class ScriptChangeHandler(FileSystemEventHandler):
    def __init__(self, script_path, target_folder):
        self.script_path = script_path
        self.target_folder = target_folder
        self.last_run = 0
        self.cooldown = 2  # seconds between runs
        
    def on_modified(self, event):
        if event.is_directory:
            return
            
        if event.src_path.endswith('.py'):
            current_time = time.time()
            if current_time - self.last_run > self.cooldown:
                print(f"\n[{time.strftime('%Y-%m-%d %H:%M:%S')}] 🔄 File changed: {os.path.basename(event.src_path)}")
                print(f"[{time.strftime('%Y-%m-%d %H:%M:%S')}] 🚀 Restarting script...")
                
                try:
                    # Run the script
                    result = subprocess.run([
                        sys.executable, 
                        self.script_path, 
                        self.target_folder
                    ], capture_output=True, text=True, timeout=300)
                    
                    if result.stdout:
                        print(f"✅ STDOUT:\n{result.stdout}")
                    if result.stderr:
                        print(f"⚠️ STDERR:\n{result.stderr}")
                        
                    print(f"[{time.strftime('%Y-%m-%d %H:%M:%S')}] ✅ Script completed")
                    
                except subprocess.TimeoutExpired:
                    print(f"❌ Script timed out after 5 minutes")
                except Exception as e:
                    print(f"❌ Error running script: {e}")
                
                self.last_run = current_time

def main():
    if len(sys.argv) < 2:
        print("Usage: python file_watcher.py <target_folder>")
        print("Example: python file_watcher.py INDIA-main")
        sys.exit(1)
    
    target_folder = sys.argv[1]
    script_path = "/app/scripts/Script_runner.py"
    
    if not os.path.exists(script_path):
        print(f"❌ Script not found: {script_path}")
        sys.exit(1)
    
    if not os.path.exists(f"/app/scripts/{target_folder}"):
        print(f"❌ Target folder not found: /app/scripts/{target_folder}")
        sys.exit(1)
    
    print(f"👀 Starting file watcher for /app/scripts/{target_folder}")
    print(f"📂 Monitoring Python files for changes...")
    print(f"🔄 Script will restart automatically when files change")
    print(f"⏹️ Press Ctrl+C to stop")
    
    # Create event handler and observer
    event_handler = ScriptChangeHandler(script_path, f"/app/scripts/{target_folder}")
    observer = Observer()
    observer.schedule(event_handler, "/app/scripts", recursive=True)
    
    try:
        # Start the observer
        observer.start()
        
        # Run initial script execution
        print(f"\n[{time.strftime('%Y-%m-%d %H:%M:%S')}] 🚀 Running initial script execution...")
        try:
            result = subprocess.run([
                sys.executable, 
                script_path, 
                f"/app/scripts/{target_folder}"
            ], capture_output=True, text=True, timeout=300)
            
            if result.stdout:
                print(f"✅ STDOUT:\n{result.stdout}")
            if result.stderr:
                print(f"⚠️ STDERR:\n{result.stderr}")
                
            print(f"[{time.strftime('%Y-%m-%d %H:%M:%S')}] ✅ Initial script completed")
            
        except subprocess.TimeoutExpired:
            print(f"❌ Initial script timed out after 5 minutes")
        except Exception as e:
            print(f"❌ Error running initial script: {e}")
        
        # Keep the script running
        while True:
            time.sleep(1)
            
    except KeyboardInterrupt:
        print(f"\n[{time.strftime('%Y-%m-%d %H:%M:%S')}] ⏹️ Stopping file watcher...")
        observer.stop()
    
    observer.join()
    print(f"[{time.strftime('%Y-%m-%d %H:%M:%S')}] 👋 File watcher stopped")

if __name__ == "__main__":
    main()
