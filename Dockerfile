FROM python:3.11-slim AS base

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    TORCH_DEVICE=cpu

RUN apt-get update && \
    apt-get install -y --no-install-recommends \
        libglib2.0-0 \
        libgl1 \
        poppler-utils \
        ffmpeg \
        libavformat-dev \
        libavcodec-dev \
        libavutil-dev \
        libswscale-dev \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

# Install CPU-only PyTorch + torchvision first to avoid pulling the ~2 GB CUDA variant
RUN pip install --no-cache-dir \
    torch torchvision \
    --index-url https://download.pytorch.org/whl/cpu

# Install application dependencies (chandra-ocr will reuse the torch already present)
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy the model-download helper and application code
COPY download_models.py .
COPY app/ app/

# Pre-download model weights so the first request is fast.
# Remove this line for a smaller image (models download on first request).
RUN python download_models.py

EXPOSE 8000

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
