# =============================================================================
# Dockerfile — Elastic Agent Builder Gateway
# =============================================================================
# Multi-stage build for the FastAPI gateway that orchestrates the
# multi-agent system.
# =============================================================================

FROM python:3.11-slim AS base

WORKDIR /app

# Install system dependencies
RUN apt-get update && apt-get install -y --no-install-recommends \
    curl \
    && rm -rf /var/lib/apt/lists/*

# Install Python dependencies
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy application code
COPY agent_builder/ /app/agent_builder/
COPY gateway/ /app/gateway/
COPY data/ /app/data/

# Expose gateway port
EXPOSE 8000

# Health check
HEALTHCHECK --interval=15s --timeout=10s --retries=3 \
    CMD curl -sf http://localhost:8000/health || exit 1

# Start the gateway
CMD ["uvicorn", "gateway.main:app", "--host", "0.0.0.0", "--port", "8000"]
