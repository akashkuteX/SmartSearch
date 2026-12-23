FROM python:3.12-slim

# Python runtime configuration
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    HF_HOME=/home/appuser/.cache/huggingface

WORKDIR /app

# System dependencies
RUN apt-get update \
    && apt-get install -y --no-install-recommends \
        ca-certificates \
        libgomp1 \
    && rm -rf /var/lib/apt/lists/*

# Create a non-root application user
RUN useradd --create-home --uid 10001 appuser \
    && mkdir -p /home/appuser/.cache/huggingface \
    && chown -R appuser:appuser /home/appuser

# Install CPU-only PyTorch before application dependencies
COPY backend/requirements.txt ./requirements.txt

RUN python -m pip install \
    --index-url https://download.pytorch.org/whl/cpu \
    torch

RUN python -m pip install -r requirements.txt \
    && python -m pip check

# Copy application code
COPY --chown=appuser:appuser backend/ ./backend/

# Prepare writable shared manifest directory
RUN mkdir -p /app/data \
    && chown appuser:appuser /app/data
    
USER appuser

EXPOSE 8001

CMD ["python", "-m", "uvicorn", "backend.app.main:app", "--host", "0.0.0.0", "--port", "8001"]