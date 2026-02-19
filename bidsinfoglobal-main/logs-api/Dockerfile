FROM python:3.12-slim

WORKDIR /app

# Install dependencies first for better caching
COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt

# Copy application code
COPY main.py ./
COPY api/ ./api/

# (Optional) Use a non-root user for security
RUN useradd -m appuser && chown -R appuser /app
USER appuser

ENV LOGS_BASE=/app/cron_logs
ENV SCRIPTS_BASE=/app/scripts
ENV LOGS_API_KEY=bids-logs-2025-docker

EXPOSE 8080

CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8080"] 