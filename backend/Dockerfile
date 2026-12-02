# syntax=docker/dockerfile:1.7
FROM python:3.12-slim

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    PYTHONPATH=/app

RUN --mount=type=cache,target=/var/cache/apt,sharing=locked \
    --mount=type=cache,target=/var/lib/apt,sharing=locked \
    apt-get update && apt-get install -y --no-install-recommends \
        libpq5 libjpeg62-turbo zlib1g libwebp7 curl postgresql-client \
        libgl1 libglib2.0-0 libxcb1 libxrender1 libsm6 libxext6

RUN groupadd --gid 1000 appuser \
 && useradd  --uid 1000 --gid 1000 --create-home --shell /bin/bash appuser \
 && mkdir -p /home/appuser/.cache \
 && chown -R appuser:appuser /home/appuser/.cache

WORKDIR /app

# 1. web dependencies (change rarely)
COPY requirements.txt .
RUN --mount=type=cache,target=/root/.cache/pip pip install -r requirements.txt

# 2. heavy ML dependencies (torch etc.); only for ML images
ARG INSTALL_ML=0
ARG ML_VARIANT=cpu
COPY app/ml/requirements-ml.txt /tmp/req-cpu.txt
COPY app/ml/requirements-ml-cuda.txt /tmp/req-cuda.txt
RUN --mount=type=cache,target=/root/.cache/pip \
    if [ "$INSTALL_ML" = "1" ]; then \
      if [ "$ML_VARIANT" = "cuda" ]; then pip install -r /tmp/req-cuda.txt; \
      else pip install -r /tmp/req-cpu.txt; fi; \
    fi && rm -f /tmp/req-cpu.txt /tmp/req-cuda.txt

# 3. small ML extras (changes often, cheap to rebuild)
COPY app/ml/requirements-ml-extra.txt /tmp/req-extra.txt
RUN --mount=type=cache,target=/root/.cache/pip \
    if [ "$INSTALL_ML" = "1" ]; then pip install -r /tmp/req-extra.txt; fi \
 && rm -f /tmp/req-extra.txt

COPY --chown=appuser:appuser . .
USER appuser
EXPOSE 5000
CMD ["gunicorn", "-w", "4", "-k", "gthread", "--threads", "4", "-b", "0.0.0.0:5000", "--access-logfile", "-", "--error-logfile", "-", "app:create_app()"]