#!/usr/bin/env bash
# Pixora - reclaim Docker disk space SAFELY.
#
# What fills the disk when you run Pixora:
#   * old image layers left behind by every rebuild (torch layers are GBs each)
#   * BuildKit cache (pip wheels, apt, layer cache) - grows on every build
#   * stopped containers
#   * unbounded container logs (now capped in docker-compose.yml)
#   * model downloads in the `ml_cache` volume (each model you tried stays there)
#   * generated images in MinIO, rows in Postgres (your data - never auto-deleted)
#
# This script NEVER runs `docker volume prune` / `system prune --volumes`:
# those would delete your database, uploads and downloaded models.
#
# Usage:
#   ./scripts/docker-cleanup.sh            report + safe cleanup (dangling images, stopped
#                                          containers, build cache older than 7 days)
#   ./scripts/docker-cleanup.sh --report   only show where space is going
#   ./scripts/docker-cleanup.sh --deep     also drop ALL build cache and unused images
#                                          (next build re-downloads; slower but frees most)
#   ./scripts/docker-cleanup.sh --models   also list model files cached in ml_cache

set -euo pipefail
cd "$(dirname "$0")/.."

MODE=safe; MODELS=0
for a in "$@"; do
  case "$a" in
    --report) MODE=report ;;
    --deep)   MODE=deep ;;
    --models) MODELS=1 ;;
    -h|--help) sed -n '2,24p' "$0"; exit 0 ;;
    *) echo "Unknown option: $a"; exit 2 ;;
  esac
done

docker info >/dev/null 2>&1 || { echo "Docker daemon not reachable."; exit 1; }

echo "=== Docker disk usage (before) ==="
docker system df
echo
echo "=== Biggest images ==="
docker images --format '{{.Size}}\t{{.Repository}}:{{.Tag}}' | sort -hr | head -8
echo
echo "=== Volumes (your data - not touched) ==="
docker system df -v 2>/dev/null | sed -n '/^Local Volumes/,/^$/p' | head -15

if [ "$MODELS" = 1 ] || [ "$MODE" = report ]; then
  echo
  echo "=== Model cache inside ml_cache (HuggingFace / torch / u2net) ==="
  docker run --rm -v pixora_ml_cache:/c alpine sh -c \
    'du -sh /c/* 2>/dev/null; echo; du -sh /c/huggingface/hub/* 2>/dev/null | sort -hr | head -15' 2>/dev/null \
    || echo "(ml_cache volume not found yet)"
  echo "To delete one unused model: docker run --rm -v pixora_ml_cache:/c alpine rm -rf /c/huggingface/hub/<models--name>"
  echo "(it will simply be re-downloaded if used again)"
fi

[ "$MODE" = report ] && exit 0

echo
echo "=== Cleaning ==="
docker container prune -f
docker image prune -f                                  # dangling only
if [ "$MODE" = deep ]; then
  docker builder prune -af                             # all build cache
  docker image prune -af --filter "until=24h"          # unused images (not used by any container)
else
  docker builder prune -f --filter "until=168h"        # cache older than 7 days
fi

echo
echo "=== Docker disk usage (after) ==="
docker system df

cat <<'N'

Note for Windows / WSL2 / Docker Desktop: the virtual disk file (ext4.vhdx) does NOT
shrink by itself after cleanup, so Windows may still show the space as used.
To give it back:  close Docker Desktop, run `wsl --shutdown`, then compact the
vhdx (Optimize-VHD -Path <path-to-ext4.vhdx> -Mode Full, or diskpart > compact vdisk).
N
