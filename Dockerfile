FROM python:3.12-slim-bookworm

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app

# Install dependencies first so Docker caches this layer when only app code changes
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy application code (secrets, .venv, .git, and data/ are excluded via .dockerignore)
COPY . .

# Run as a non-root user.
# Note: Persistent data lives in PostgreSQL's `postgres_data` volume (docker-compose.yml),
# not inside the container filesystem, so no writable /app/data directory is created.
RUN useradd --create-home --shell /bin/false appuser
USER appuser

EXPOSE 5000

# Hit the dedicated public /healthz endpoint (not /, which requires authentication)
HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:5000/healthz')" || exit 1

# Use gunicorn.conf.py to keep 1 worker process (required for in-process SSE & rate limiting)
CMD ["gunicorn", "-c", "gunicorn.conf.py", "--bind", "0.0.0.0:5000", "run:app"]
