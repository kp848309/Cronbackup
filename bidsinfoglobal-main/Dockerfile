FROM python:3.12-slim

WORKDIR /app

# Install system dependencies
RUN apt-get update && apt-get install -y \
    chromium chromium-driver \
    jq \
    curl \
    unzip \
    inotify-tools \
    cron \
    supervisor \
    tzdata \
    && apt-get clean \
    && rm -rf /var/lib/apt/lists/*

# Environment variables for Chromium
ENV CHROME_BIN=/usr/bin/chromium
ENV CHROMEDRIVER_PATH=/usr/lib/chromium/chromedriver

# Copy requirements first for better caching
COPY requirements.txt .

# Install Python dependencies with caching
RUN pip install --no-cache-dir -r requirements.txt && \
    pip cache purge

# Copy project files
COPY . /app

# Create required folders and set 777 permissions
RUN mkdir -p /app/cron_logs /app/logs /app/jsonfile /app/push_logs /app/archive && \
    chmod -R 777 /app/cron_logs /app/logs /app/jsonfile /app/push_logs /app/archive

# Create cron.d directory for cron jobs
RUN mkdir -p /etc/cron.d

ENV PYTHONPATH="/app:$PYTHONPATH"
ENV TORCH_USE_NNPACK=0

# Copy and set entrypoint
COPY entrypoint.sh /app/entrypoint.sh
RUN chmod +x /app/entrypoint.sh
RUN chmod +x /app/scripts/push_runner.py

# Make file watcher executable
RUN chmod +x /app/file_watcher.py

# Copy supervisor configuration
COPY supervisord.conf /etc/supervisor/conf.d/supervisord.conf

# Create supervisor log directory
RUN mkdir -p /var/log/supervisor

# Timezone will be set dynamically in entrypoint.sh based on schedule_config.json

ENTRYPOINT ["/app/entrypoint.sh"]
