# ============================================================================
# Stage 1: Build giao diện React + TypeScript (frontend/dist)
# ============================================================================
FROM node:20-alpine AS frontend-builder
WORKDIR /app/frontend
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci
COPY frontend/ ./
RUN npm run build

# ============================================================================
# Stage 2: Backend FastAPI + AutoIngestScheduler + BAAI/bge-m3 (CPU optimized)
# ============================================================================
FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

RUN apt-get update && apt-get install -y --no-install-recommends \
    libglib2.0-0 \
    libgl1 \
    libgomp1 \
    curl \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /workspace/backend

COPY backend/requirements.txt ./
# Cài bản PyTorch CPU gọn nhẹ (~180MB thay vì ~2.5GB bản GPU CUDA) cho VPS CPU
RUN pip install --index-url https://download.pytorch.org/whl/cpu torch>=2.2.0 \
    && pip install -r requirements.txt

COPY backend/ /workspace/backend/
COPY --from=frontend-builder /app/frontend/dist /workspace/frontend/dist

RUN mkdir -p /workspace/backend/data

EXPOSE 8000

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
