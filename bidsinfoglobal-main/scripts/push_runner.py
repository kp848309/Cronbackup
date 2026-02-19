import os
import subprocess
from pathlib import Path
from datetime import datetime

# Define base paths
LOCK_FILE = "/tmp/tender_data_push.lock"
JSON_DIR = "/app/jsonfile"
PY_SCRIPT = "/app/scripts/tender_data_push.py"
PUSH_LOG_DIR = "/app/push_logs"

# Date strings
today_str = datetime.now().strftime('%Y-%m-%d')
LOG_FILE = os.path.join(PUSH_LOG_DIR, f"{today_str}.log")
PROCESSED_FILE = os.path.join(PUSH_LOG_DIR, f"processed_{today_str}.txt")

# Ensure log directory exists
os.makedirs(PUSH_LOG_DIR, exist_ok=True)

def log(message, level="INFO"):
    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    formatted = f"[{timestamp}] [{level}] {message}"
    with open(LOG_FILE, "a") as f:
        f.write(formatted + "\n")
    print(formatted)

def read_processed():
    if not os.path.exists(PROCESSED_FILE):
        return set()
    with open(PROCESSED_FILE) as f:
        return set(line.strip() for line in f)

def write_processed(filenames):
    with open(PROCESSED_FILE, "w") as f:
        for name in sorted(filenames):
            f.write(f"{name}\n")

def main():
    if os.path.exists(LOCK_FILE):
        log("Another instance is already running. Exiting.", level="WARNING")
        return

    Path(LOCK_FILE).touch()
    try:
        all_files = set(os.listdir(JSON_DIR))
        processed_files = read_processed()

        new_files = all_files - processed_files
        if not new_files:
            log("No new JSON files to process.")
            return

        log(f"Found {len(new_files)} new files: {', '.join(sorted(new_files))}")

        # Run the actual data push script
        result = subprocess.run(["python3", PY_SCRIPT], capture_output=True, text=True)
        if result.stdout:
            log("Script Output:\n" + result.stdout.strip(), level="INFO")
        if result.stderr:
            log("Script Error:\n" + result.stderr.strip(), level="ERROR")

        # Update processed list
        write_processed(all_files)
        log("Successfully pushed data and updated today's processed list.")

    except Exception as e:
        log(f"Exception occurred: {e}", level="CRITICAL")

    finally:
        if os.path.exists(LOCK_FILE):
            os.remove(LOCK_FILE)

if __name__ == "__main__":
    main()
