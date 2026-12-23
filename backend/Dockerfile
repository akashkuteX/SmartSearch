FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    HF_HOME=/home/appuser/.cache/huggingface

WORKDIR /app

# Install runtime system dependencies
RUN apt-get update \
    && apt-get install -y --no-install-recommends \
        ca-certificates \
        libgomp1 \
    && rm -rf /var/lib/apt/lists/*

# Create a non-root application user
RUN useradd --create-home --uid 10001 appuser \
    && mkdir -p /home/appuser/.cache/huggingface \
    && chown -R appuser:appuser /home/appuser

# Copy dependency definitions
COPY backend/requirements.txt ./requirements.txt
COPY backend/constraints-linux-cpu.txt ./constraints-linux-cpu.txt

# Install the verified CPU-only PyTorch version
RUN python -m pip install \
    --index-url https://download.pytorch.org/whl/cpu \
    --constraint constraints-linux-cpu.txt \
    "torch==2.16.0+cpu"

# Install application dependencies using pinned versions
RUN python -m pip install \
    --constraint constraints-linux-cpu.txt \
    --requirement requirements.txt \
    && python -m pip check

# Copy application source
COPY --chown=appuser:appuser backend/ ./backend/

# Prepare writable shared manifest directory
RUN mkdir -p /app/data \
    && chown appuser:appuser /app/data

USER appuser

EXPOSE 8001

CMD ["python", "-m", "uvicorn", "backend.app.main:app", "--host", "0.0.0.0", "--port", "8001"]