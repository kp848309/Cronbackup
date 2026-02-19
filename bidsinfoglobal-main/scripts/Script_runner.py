import os
import sys
import logging
import time
import json
from concurrent.futures import ProcessPoolExecutor, as_completed
from datetime import datetime
from subprocess import run, PIPE
from math import ceil
from collections import deque

# Helper function to get formatted timestamp with timezone
def get_timestamp():
    """Get current timestamp in timezone-aware format"""
    try:
        # Try to use get_dwt from functions module for timezone-aware time
        from bidsinfoglobal import functions as fn
        # get_dwt returns timezone-aware time, but we need to format it differently
        # So we'll get the timezone and format it ourselves
        import os
        tz_name = os.environ.get('TZ', 'Asia/Kolkata')
        tz_file = '/app/.system_timezone'
        if os.path.exists(tz_file):
            try:
                with open(tz_file, 'r') as f:
                    tz_name = f.read().strip() or tz_name
            except:
                pass
        
        from zoneinfo import ZoneInfo
        tz = ZoneInfo(tz_name)
        now = datetime.now(tz)
        return now.strftime('%Y-%m-%d %H:%M:%S %Z')
    except:
        # Fallback to system time
        return datetime.now().strftime('%Y-%m-%d %H:%M:%S')

def load_script_config(folder):
    """
    Load script_config.json from the given folder.
    Returns None if config doesn't exist (fallback to old behavior).
    """
    config_path = os.path.join(folder, 'script_config.json')
    if os.path.exists(config_path):
        try:
            with open(config_path, 'r') as f:
                config = json.load(f)
                print(f"[{get_timestamp()}] ✅ Loaded script configuration from {config_path}")
                return config
        except Exception as e:
            print(f"[{get_timestamp()}] ⚠️ Error loading script config: {e}")
            return None
    return None

def get_ordered_scripts(folder, config):
    """
    Get scripts in order based on script_config.json.
    Returns list of tuples: (script_path, order, priority, display_name)
    """
    if not config or 'execution_order' not in config:
        return None
    
    execution_order = config['execution_order']
    ordered_scripts = []
    
    for script_info in execution_order:
        # Skip disabled scripts
        if not script_info.get('enabled', True):
            print(f"[{get_timestamp()}] ⏭️ Skipping disabled script: {script_info['script_name']}")
            continue
        
        script_name = script_info['script_name']
        script_path = os.path.join(folder, script_name)
        
        # Check if script exists
        if os.path.exists(script_path):
            ordered_scripts.append({
                'path': script_path,
                'order': script_info['order'],
                'priority': script_info.get('priority', 'medium'),
                'display_name': script_info.get('display_name', script_name),
                'category': script_info.get('category', 'unknown')
            })
        else:
            print(f"[{get_timestamp()}] ⚠️ Script not found: {script_path}")
    
    # Sort by order
    ordered_scripts.sort(key=lambda x: x['order'])
    
    return ordered_scripts

def run_script(script_path, log_dir, env_vars):
    script_name = os.path.basename(script_path).replace('.py', '')
    # Create timestamped filename like: script_name_2025-01-15-22-53-16.log
    timestamp = datetime.now().strftime('%Y-%m-%d-%H-%M-%S')
    log_file_path = os.path.join(log_dir, f"{script_name}_{timestamp}.log")

    with open(log_file_path, 'a') as log_file:
        log_file.write(f"\n[{get_timestamp()}] 🚀 Starting {script_name}\n{'='*60}\n")

        # Ensure TZ is in environment for child process
        env_with_tz = env_vars.copy()
        if 'TZ' not in env_with_tz:
            # Try to get TZ from system
            tz = os.environ.get('TZ')
            if tz:
                env_with_tz['TZ'] = tz
            # Or read from config file
            elif os.path.exists('/app/.system_timezone'):
                try:
                    with open('/app/.system_timezone', 'r') as f:
                        env_with_tz['TZ'] = f.read().strip()
                except Exception:
                    pass

        result = run(
            [sys.executable, script_path],
            stdout=PIPE,
            stderr=PIPE,
            text=True,
            env=env_with_tz
        )

        if result.stdout:
            log_file.write(f"[{get_timestamp()}] ✅ STDOUT:\n{result.stdout}\n")
        if result.stderr:
            log_file.write(f"[{get_timestamp()}] ❌ STDERR:\n{result.stderr}\n")

        log_file.write(f"[{get_timestamp()}] ✅ Finished {script_name}\n{'='*60}\n")

    return script_name

def find_all_scripts(folder):
    """Find all .py scripts in folder (unordered - legacy mode)"""
    if not os.path.exists(folder):
        print(f"[{get_timestamp()}] ⚠️ Skipping {folder}: Path does not exist.")
        return []

    py_files = [f for f in os.listdir(folder) if f.endswith('.py') and not f.startswith('__')]
    full_paths = [os.path.join(folder, f) for f in py_files]
    print(f"[{get_timestamp()}] 📂 Found {len(full_paths)} scripts in {folder}")
    return full_paths

def main():
    """Main execution function"""
    folder_paths = sys.argv[1:]

    if not folder_paths:
        print(f"[{get_timestamp()}] ❌ No folder path provided.")
        sys.exit(1)

    # Ensure log directory exists (keep date folder structure)
    DATE_FOLDER = datetime.now().strftime('%Y-%m-%d')

    # Detect if running in Docker or locally
    if os.path.exists("/app"):
        # Running in Docker
        LOG_DIR = os.path.join("/app/cron_logs", DATE_FOLDER)
    else:
        # Running locally - use project directory
        script_dir = os.path.dirname(os.path.abspath(__file__))
        project_root = os.path.dirname(script_dir)
        LOG_DIR = os.path.join(project_root, "cron_logs", DATE_FOLDER)

    os.makedirs(LOG_DIR, exist_ok=True)

    env = os.environ.copy()
    env["PYTHONWARNINGS"] = "ignore::UserWarning"

    # Gather all scripts from all folders (with or without ordering)
    all_scripts = []
    script_metadata = {}  # Store metadata for ordered execution

    for folder in folder_paths:
        if not os.path.exists(folder):
            print(f"[{get_timestamp()}] ⚠️ Skipping {folder}: Path does not exist.")
            continue
        
        # Try to load script config for ordered execution
        config = load_script_config(folder)
        
        if config:
            # Ordered execution mode
            ordered_scripts = get_ordered_scripts(folder, config)
            if ordered_scripts:
                print(f"[{get_timestamp()}] 📋 Using ordered execution for {folder}")
                print(f"[{get_timestamp()}] 📊 Total enabled scripts: {len(ordered_scripts)}")
                
                # Group by priority
                priority_counts = {}
                for script in ordered_scripts:
                    priority = script['priority']
                    priority_counts[priority] = priority_counts.get(priority, 0) + 1
                    all_scripts.append(script['path'])
                    script_metadata[script['path']] = script
                
                print(f"[{get_timestamp()}] 📊 Priority breakdown: High={priority_counts.get('high', 0)}, Medium={priority_counts.get('medium', 0)}, Low={priority_counts.get('low', 0)}")
            else:
                # Fallback to unordered
                print(f"[{get_timestamp()}] ⚠️ Config loaded but no valid scripts found, using unordered execution")
                all_scripts.extend(find_all_scripts(folder))
        else:
            # Legacy unordered execution mode
            print(f"[{get_timestamp()}] 📂 No script_config.json found, using unordered execution for {folder}")
            all_scripts.extend(find_all_scripts(folder))

    if not all_scripts:
        print(f"[{get_timestamp()}] ❌ No scripts found in any of the provided folders.")
        sys.exit(1)

    print(f"[{get_timestamp()}] 🚀 Starting script execution with max {10} workers")
    print(f"[{get_timestamp()}] 📊 Total scripts to run: {len(all_scripts)}")

    # Show execution order if available
    if script_metadata:
        print(f"[{get_timestamp()}] 📋 Execution mode: ORDERED (respecting script_config.json)")
        print(f"[{get_timestamp()}] 📌 Scripts will execute in priority order: High → Medium → Low")
    else:
        print(f"[{get_timestamp()}] 📋 Execution mode: UNORDERED (legacy mode)")

    # Use exactly 3 workers
    MAX_WORKERS = 3
    script_queue = deque(all_scripts)
    running = {}
    completed_count = 0

    with ProcessPoolExecutor(max_workers=MAX_WORKERS) as executor:
        # Start initial batch of 10 scripts
        for _ in range(min(MAX_WORKERS, len(script_queue))):
            script = script_queue.popleft()
            future = executor.submit(run_script, script, LOG_DIR, env)
            running[future] = script
        
            # Show enhanced logging with metadata
            if script in script_metadata:
                meta = script_metadata[script]
                print(f"[{get_timestamp()}] 🆕 Started [{meta['order']}]: {meta['display_name']} (Priority: {meta['priority']}, Category: {meta['category']})")
            else:
                print(f"[{get_timestamp()}] 🆕 Started: {os.path.basename(script)}")
        
        print(f"[{get_timestamp()}] 📊 Active workers: {len(running)}/{MAX_WORKERS} | Queue: {len(script_queue)} remaining")

        # Process completed scripts and start new ones
        while running:
            # Wait for at least one future to complete
            # IMPORTANT: Create a new as_completed iterator each time to see newly added futures
            done_futures = []
            for future in as_completed(running):
                done_futures.append(future)
                # Break after processing ONE future to restart the loop
                # This ensures as_completed() sees any newly added futures
                break
            
            # Process the completed future
            for future in done_futures:
                script = running.pop(future)
                try:
                    script_name = os.path.basename(script)
                    future.result()
                    completed_count += 1
                    
                    # Show enhanced completion logging with metadata
                    if script in script_metadata:
                        meta = script_metadata[script]
                        print(f"[{get_timestamp()}] ✅ Completed [{meta['order']}]: {meta['display_name']} ({completed_count}/{len(all_scripts)})")
                    else:
                        print(f"[{get_timestamp()}] ✅ Completed: {script_name} ({completed_count}/{len(all_scripts)})")
                except Exception as e:
                    completed_count += 1
                    script_name = os.path.basename(script)
                    
                    # Show enhanced error logging with metadata
                    if script in script_metadata:
                        meta = script_metadata[script]
                        print(f"[{get_timestamp()}] ❌ Error running [{meta['order']}]: {meta['display_name']} - {e}")
                    else:
                        print(f"[{get_timestamp()}] ❌ Error running {script_name}: {e}")

                # Immediately start next script if any are waiting
                if script_queue:
                    next_script = script_queue.popleft()
                    next_future = executor.submit(run_script, next_script, LOG_DIR, env)
                    running[next_future] = next_script
                    
                    # Show enhanced logging with metadata
                    if next_script in script_metadata:
                        meta = script_metadata[next_script]
                        print(f"[{get_timestamp()}] 🆕 Started [{meta['order']}]: {meta['display_name']} (Priority: {meta['priority']}, Category: {meta['category']})")
                    else:
                        print(f"[{get_timestamp()}] 🆕 Started: {os.path.basename(next_script)}")
                        
                    print(f"[{get_timestamp()}] 📊 Active workers: {len(running)}/{MAX_WORKERS} | Queue: {len(script_queue)} remaining")

    print(f"[{get_timestamp()}] 🎉 All {len(all_scripts)} scripts completed.")

if __name__ == '__main__':
    main()
