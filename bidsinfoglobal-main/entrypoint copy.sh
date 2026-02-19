#!/bin/bash
set -e

key="india"  # set this appropriately
mkdir -p /app/cron_logs

echo "[$(date)] 🕒 Running Script_runner.py for /app/scripts/INDIA-main" >> /app/cron_logs/${key}.log
/usr/local/bin/python /app/scripts/Script_runner.py /app/scripts/INDIA-main >> /app/cron_logs/${key}.log 2>&1

echo "Finished running script."

# echo "Generating cron jobs from config..."

# mkdir -p /app/cron_logs

# CRON_FILE="/etc/cron.d/script-runner-cron"

# # Set environment variables for cron
# echo "PYTHONPATH=/app" > "$CRON_FILE"
# echo "PATH=/usr/local/sbin:/usr/local/bin:/sbin:/bin:/usr/sbin:/usr/bin" >> "$CRON_FILE"
# echo "" >> "$CRON_FILE"

# jq -c 'to_entries[]' /app/config/schedule_config.json | while read -r entry; do
#     key=$(echo "$entry" | jq -r '.key')
#     folder=$(echo "$entry" | jq -r '.value.folder')
#     schedule=$(echo "$entry" | jq -r '.value.schedule')
#     timezone=$(echo "$entry" | jq -r '.value.timezone // "UTC"')

#     minute=$(echo "$schedule" | cut -d' ' -f1)
#     hour=$(echo "$schedule" | cut -d' ' -f2)
#     rest=$(echo "$schedule" | cut -d' ' -f3-)

#     if [[ "$minute" =~ ^[0-9]+$ && "$hour" =~ ^[0-9]+$ ]]; then
#         # Convert from local timezone to UTC
#         utc_minute=$(TZ="$timezone" date -d "$hour:$minute today" -u +"%M")
#         utc_hour=$(TZ="$timezone" date -d "$hour:$minute today" -u +"%H")
#     else
#         utc_minute="$minute"
#         utc_hour="$hour"
#     fi

#     # Debug output (to confirm what will be set)
#     echo "🕒 [$timezone] Local schedule: $hour:$minute → UTC: $utc_hour:$utc_minute"

#     # Write cron line
#     echo "$utc_minute $utc_hour $rest root echo \"[\$(date)] 🕒 Running Script_runner.py for /app/$folder\" >> /app/cron_logs/${key}.log && /usr/local/bin/python /app/scripts/Script_runner.py /app/$folder >> /app/cron_logs/${key}.log 2>&1" >> "$CRON_FILE"
# done

# # Add push_runner job (runs every hour)
# echo "0 * * * * root /usr/local/bin/python /app/scripts/push_runner.py >> /app/cron_logs/push_runner.log 2>&1" >> "$CRON_FILE"


# chmod 0644 "$CRON_FILE"

# echo "Cron jobs created:"
# cat "$CRON_FILE"

echo "Starting supervisor..."
exec /usr/bin/supervisord -n -c /etc/supervisor/supervisord.conf
