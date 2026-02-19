#!/bin/bash
set -e

# key="india"  # set this appropriately
# mkdir -p /app/cron_logs

# echo "[$(date)] 🕒 Running Script_runner.py for /app/scripts/INDIA-main" >> /app/cron_logs/${key}.log
# /usr/local/bin/python /app/scripts/Script_runner.py /app/scripts/INDIA-main >> /app/cron_logs/${key}.log 2>&1

# echo "Finished running script."

echo "Generating cron jobs from config..."

mkdir -p /app/cron_logs

# Ensure cron.d directory exists
mkdir -p /etc/cron.d

CRON_FILE="/etc/cron.d/script-runner-cron"

# Check if schedule config exists
if [ ! -f "/app/config/schedule_config.json" ]; then
    echo "Error: /app/config/schedule_config.json not found!"
    exit 1
fi

# Set environment variables for cron
echo "PYTHONPATH=/app" > "$CRON_FILE"
echo "PATH=/usr/local/sbin:/usr/local/bin:/sbin:/bin:/usr/sbin:/usr/bin" >> "$CRON_FILE"
echo "" >> "$CRON_FILE"

# Parse schedule config and create cron entries
jq -c 'to_entries[]' /app/config/schedule_config.json | while read -r entry; do
    key=$(echo "$entry" | jq -r '.key')
    folder=$(echo "$entry" | jq -r '.value.folder')
    schedule=$(echo "$entry" | jq -r '.value.schedule')
    timezone=$(echo "$entry" | jq -r '.value.timezone // "UTC"')

    echo "Processing schedule for key: $key, folder: $folder, schedule: $schedule, timezone: $timezone"

    minute=$(echo "$schedule" | cut -d' ' -f1)
    hour=$(echo "$schedule" | cut -d' ' -f2)
    rest=$(echo "$schedule" | cut -d' ' -f3-)

    if [[ "$minute" =~ ^[0-9]+$ && "$hour" =~ ^[0-9]+$ ]]; then
        # Convert from local timezone to UTC
        # Create a date string in the target timezone and convert to UTC
        local_time=$(printf "%02d:%02d" "$hour" "$minute")
        utc_time=$(date -d "TZ=\"$timezone\" $local_time today" -u +"%H:%M")
        utc_hour=$(echo "$utc_time" | cut -d':' -f1)
        utc_minute=$(echo "$utc_time" | cut -d':' -f2)
    else
        utc_minute="$minute"
        utc_hour="$hour"
    fi

    # Debug output (to confirm what will be set)
    echo "🕒 [$timezone] Local schedule: $hour:$minute → UTC: $utc_hour:$utc_minute"

    # Write cron line
    echo "$utc_minute $utc_hour $rest root echo \"[\$(date)] 🕒 Running Script_runner.py for /app/$folder\" >> /app/cron_logs/${key}.log && /usr/local/bin/python /app/scripts/Script_runner.py /app/$folder >> /app/cron_logs/${key}.log 2>&1" >> "$CRON_FILE"
done

echo "Successfully parsed schedule configuration"

chmod 0644 "$CRON_FILE"

echo "Cron jobs created:"
cat "$CRON_FILE"

echo "Starting supervisor..."
exec /usr/bin/supervisord -n -c /etc/supervisor/supervisord.conf
