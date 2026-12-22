# Agri-Vision API (FastAPI + Zone 1 edge pipeline). CPU-only image.
#   docker build -t agrivision-api .
#   docker run -p 8000:8000 --env-file .env agrivision-api
FROM python:3.12-slim AS base

ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1 \
    HF_HOME=/models/hf AGRIVISION_MODEL_CACHE=/models/cache \
    AGRIVISION_DB_PATH=/data/farm_memory.db AGRIVISION_UPLOAD_DIR=/data/uploads

RUN apt-get update && apt-get install -y --no-install-recommends libgl1 libglib2.0-0 curl \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app
COPY requirements.txt .
# CPU wheels for torch keep the image ~1.5 GB smaller than the default CUDA build.
RUN pip install --extra-index-url https://download.pytorch.org/whl/cpu -r requirements.txt

COPY src ./src
COPY eval ./eval
COPY bench ./bench
COPY training ./training

# Non-root user; data + model caches are volumes.
RUN useradd --create-home --uid 10001 app && mkdir -p /data /models && chown -R app /data /models /app
USER app

EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s --retries=3 CMD curl -fsS http://localhost:8000/api/v1/health || exit 1
CMD ["uvicorn", "src.api.main:app", "--host", "0.0.0.0", "--port", "8000", "--proxy-headers"]
