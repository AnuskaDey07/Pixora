# syntax=docker/dockerfile:1.7
#
# Layer order matters: Docker rebuilds every layer AFTER the first one that
# changed. Slowest / rarest-changing things go first, fastest / most-edited last.
#   1. apt packages            (almost never)
#   2. torch                   (almost never; ~200 MB CPU, ~2.5 GB CUDA)  ML images only
#   3. other ML packages       (occasionally)                             ML images only
#   4. web packages            (e.g. adding `groq`; small)
#   5. small extras            (changes often, cheap)
#   6. application code        (also bind-mounted by compose, so no rebuild needed)
FROM python:3.12-slim

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    PIP_DEFAULT_TIMEOUT=120 \
    PIP_RETRIES=10 \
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

ARG INSTALL_ML=0
ARG ML_VARIANT=cpu

# 2. torch (ML images only). Own layer: only requirements-torch-*.txt can invalidate it.
COPY app/ml/requirements-torch-cpu.txt  /tmp/req-torch-cpu.txt
COPY app/ml/requirements-torch-cuda.txt /tmp/req-torch-cuda.txt
RUN --mount=type=cache,target=/root/.cache/pip \
    if [ "$INSTALL_ML" = "1" ]; then \
      if [ "$ML_VARIANT" = "cuda" ]; then pip install -r /tmp/req-torch-cuda.txt; \
      else pip install -r /tmp/req-torch-cpu.txt; fi; \
    fi && rm -f /tmp/req-torch-cpu.txt /tmp/req-torch-cuda.txt

# 3. remaining ML packages (ML images only)
COPY app/ml/requirements-ml.txt      /tmp/req-cpu.txt
COPY app/ml/requirements-ml-cuda.txt /tmp/req-cuda.txt
RUN --mount=type=cache,target=/root/.cache/pip \
    if [ "$INSTALL_ML" = "1" ]; then \
      if [ "$ML_VARIANT" = "cuda" ]; then pip install -r /tmp/req-cuda.txt; \
      else pip install -r /tmp/req-cpu.txt; fi; \
    fi && rm -f /tmp/req-cpu.txt /tmp/req-cuda.txt

# 4. web dependencies (installed in every image)
COPY requirements.txt .
RUN --mount=type=cache,target=/root/.cache/pip pip install -r requirements.txt

# 5. small ML extras (changes often, cheap to rebuild)
COPY app/ml/requirements-ml-extra.txt /tmp/req-extra.txt
RUN --mount=type=cache,target=/root/.cache/pip \
    if [ "$INSTALL_ML" = "1" ]; then pip install -r /tmp/req-extra.txt; fi \
 && rm -f /tmp/req-extra.txt

# 6. code
COPY --chown=appuser:appuser . .
USER appuser
EXPOSE 5000
CMD ["gunicorn", "-w", "4", "-k", "gthread", "--threads", "4", "-b", "0.0.0.0:5000", "--access-logfile", "-", "--error-logfile", "-", "app:create_app()"]
