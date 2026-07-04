# ==============================================================
# Dockerfile — Civic Planner AI Backend
# ==============================================================
# Multi-stage build: slim Python image, non-root user, health
# check, and a minimal attack surface.
# ==============================================================

FROM python:3.12-slim AS base

# Prevent Python from buffering stdout/stderr.
ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1

WORKDIR /app

# Install OS-level dependencies (SQLite is bundled with Python).
RUN apt-get update && \
    apt-get install -y --no-install-recommends curl && \
    rm -rf /var/lib/apt/lists/*

# ------- Dependencies -------
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# ------- Application code -------
COPY . .

# Create a non-root user.
RUN adduser --disabled-password --gecos "" appuser && \
    mkdir -p /app/db && \
    chown -R appuser:appuser /app
USER appuser

# Expose the default port.
EXPOSE 5000

# Health check (Docker-native).
HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 \
    CMD curl -f http://localhost:5000/api/health || exit 1

# Run with Gunicorn in production, Flask dev server otherwise.
CMD ["gunicorn", "app:create_app()", \
     "--bind", "0.0.0.0:5000", \
     "--workers", "4", \
     "--timeout", "120", \
     "--access-logfile", "-"]
