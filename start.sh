#!/usr/bin/env bash
# Pixora - smart start.
#
# The old script ran `docker compose up --build` every time, which re-checked and
# often re-installed every image. This one first looks at what already exists:
#
#   1. Is each image built, and are its build inputs (Dockerfile / requirements /
#      frontend sources) unchanged since the last successful build?  -> skip build
#   2. Which services are already running?                           -> leave alone
#   3. Starts ONLY what is missing (`up -d --no-build`), never builds implicitly.
#   4. Waits for the API with a timeout, flags crash-looping containers, applies
#      migrations, then (optionally) attaches the Stripe webhook listener.
#
# Usage:
#   ./start.sh               normal start
#   ./start.sh --rebuild     force a rebuild of every image
#   ./start.sh --no-ml       skip the ML workers (fast, light-only dev)
#   ./start.sh --no-stripe   do not attach the Stripe listener
#   ./start.sh --no-prune    do not clean up old images/build cache after a build

set -euo pipefail
cd "$(dirname "$0")"

FORCE_BUILD=0; WITH_ML=1; WITH_STRIPE=1; DO_PRUNE=1
for arg in "$@"; do
  case "$arg" in
    --rebuild)   FORCE_BUILD=1 ;;
    --no-ml)     WITH_ML=0 ;;
    --no-stripe) WITH_STRIPE=0 ;;
    --no-prune)  DO_PRUNE=0 ;;
    -h|--help)   sed -n '2,22p' "$0"; exit 0 ;;
    *) echo "Unknown option: $arg (try --help)"; exit 2 ;;
  esac
done

START_TS=$(date +%s)
log()  { printf '\033[1;34m[pixora]\033[0m %s\n' "$*"; }
warn() { printf '\033[1;33m[pixora]\033[0m %s\n' "$*"; }
die()  { printf '\033[1;31m[pixora]\033[0m %s\n' "$*" >&2; exit 1; }

# ── Preflight ────────────────────────────────────────────────
[ -f .env ] || die ".env not found. Please run 'make setup' first."
command -v docker >/dev/null 2>&1 || die "docker is not installed or not on PATH."
docker info >/dev/null 2>&1 || die "Docker daemon is not reachable. Start Docker and retry."

PROFILE_ARGS=()
[ "$WITH_ML" = 1 ] && PROFILE_ARGS=(--profile ml)
dc() { docker compose ${PROFILE_ARGS[@]+"${PROFILE_ARGS[@]}"} "$@"; }

# portable sha256 of stdin
if command -v sha256sum >/dev/null 2>&1; then sha() { sha256sum | cut -d' ' -f1; }
else sha() { shasum -a 256 | cut -d' ' -f1; }; fi

STAMP_DIR=.pixora
mkdir -p "$STAMP_DIR"

# Hash of everything that, when changed, requires an image rebuild.
# NOTE: backend code is bind-mounted into the containers (./backend:/app), so
# editing .py files never needs a rebuild - only dependency/Dockerfile changes do.
hash_backend() {
  cat backend/Dockerfile backend/.dockerignore backend/requirements.txt \
      backend/app/ml/requirements-*.txt | sha
}
hash_frontend() {
  find frontend -type f -not -path '*/node_modules/*' -not -path '*/dist/*' -print0 \
    | sort -z | xargs -0 cat | sha
}

# need_build <image-tag> <stamp-name> <current-hash>  -> 0 (yes) / 1 (no)
need_build() {
  local image="$1" name="$2" cur="$3"
  [ "$FORCE_BUILD" = 1 ] && return 0
  docker image inspect "$image" >/dev/null 2>&1 || return 0          # image missing
  [ -f "$STAMP_DIR/$name" ] && [ "$(cat "$STAMP_DIR/$name")" = "$cur" ] || return 0
  return 1
}

# ── 1. Decide what needs building ────────────────────────────
BACKEND_HASH=$(hash_backend)
FRONTEND_HASH=$(hash_frontend)

BUILD_SERVICES=()   # compose service names to build
STAMPS=()           # "name=hash" to record after a successful build

if need_build pixora-backend:dev backend-web "$BACKEND_HASH"; then
  log "web image  : needs build (missing or dependencies changed)"
  BUILD_SERVICES+=(api); STAMPS+=("backend-web=$BACKEND_HASH")
else
  log "web image  : up to date - skipping build"
fi

if [ "$WITH_ML" = 1 ]; then
  if need_build pixora-backend-ml:dev backend-ml "$BACKEND_HASH"; then
    log "ml image   : needs build (missing or dependencies changed)"
    warn "            first ML build downloads torch + models' libraries (~1 GB); later builds reuse cached layers."
    BUILD_SERVICES+=(worker-ml); STAMPS+=("backend-ml=$BACKEND_HASH")
  else
    log "ml image   : up to date - skipping build"
  fi
fi

if need_build pixora-frontend:dev frontend "$FRONTEND_HASH"; then
  log "frontend   : needs build (missing or sources changed)"
  BUILD_SERVICES+=(frontend); STAMPS+=("frontend=$FRONTEND_HASH")
else
  log "frontend   : up to date - skipping build"
fi

# ── 2. Build only what is needed ─────────────────────────────
BUILT=0
if [ "${#BUILD_SERVICES[@]}" -gt 0 ]; then
  log "building: ${BUILD_SERVICES[*]}"
  B_TS=$(date +%s)
  dc build "${BUILD_SERVICES[@]}" || die "Build failed. Nothing was started. Fix the error above and re-run."
  for s in "${STAMPS[@]}"; do printf '%s' "${s#*=}" > "$STAMP_DIR/${s%%=*}"; done
  BUILT=1
  log "build finished in $(( $(date +%s) - B_TS ))s"
fi

# ── 3. Show what is already up, start only the rest ─────────
# `frontend` is a one-shot build job (exits after copying dist/), so it is never "running".
ALL=$(dc config --services | grep -vx frontend | sort)
RUNNING=$(dc ps --status running --services 2>/dev/null | sort || true)
ALREADY=""; TODO=""
for s in $ALL; do
  if printf '%s\n' "$RUNNING" | grep -Fxq "$s"; then ALREADY="$ALREADY $s"; else TODO="$TODO $s"; fi
done
log "already running:${ALREADY:- (none)}"
log "will start     :${TODO:- (nothing - everything is up)}"

# --no-build: never silently rebuild here. Compose only creates/starts what is
# missing or whose config changed; running, unchanged containers are untouched.
dc up -d --no-build

# ── 4. Wait for the API (with a timeout) ─────────────────────
WAIT_MAX=300; waited=0
log "waiting for API to be healthy (timeout ${WAIT_MAX}s)..."
while :; do
  status=$(docker inspect -f '{{.State.Health.Status}}' pixora-api 2>/dev/null || echo "missing")
  [ "$status" = "healthy" ] && break
  state=$(docker inspect -f '{{.State.Status}}' pixora-api 2>/dev/null || echo "missing")
  if [ "$state" = "exited" ] || [ "$state" = "dead" ] || [ "$state" = "missing" ]; then
    docker logs --tail 40 pixora-api 2>&1 || true
    die "pixora-api is $state. See log above."
  fi
  if [ "$waited" -ge "$WAIT_MAX" ]; then
    docker logs --tail 40 pixora-api 2>&1 || true
    die "API not healthy after ${WAIT_MAX}s (status: $status). See log above."
  fi
  sleep 2; waited=$((waited + 2))
  [ $((waited % 20)) -eq 0 ] && log "  still waiting... ${waited}s (api: $status)"
done
log "API healthy after ${waited}s"

# ── 5. Migrations (idempotent: no-op when already at head) ───
log "applying database migrations..."
dc exec -T api flask db upgrade

# ── 6. Flag crash-looping / failed containers ────────────────
sleep 3
BAD=$(docker ps -a --filter label=com.docker.compose.project=pixora \
        --format '{{.Names}}|{{.Status}}' \
      | grep -E '\|(Restarting|Exited \([1-9])' || true)
if [ -n "$BAD" ]; then
  warn "these containers are not healthy:"
  printf '%s\n' "$BAD" | while IFS='|' read -r name st; do
    warn "  $name  ->  $st"
    docker logs --tail 15 "$name" 2>&1 | sed 's/^/        /' || true
  done
else
  log "all containers look healthy"
fi

# ── 7. Housekeeping after a build (frees disk, never touches volumes/data) ──
if [ "$BUILT" = 1 ] && [ "$DO_PRUNE" = 1 ]; then
  log "cleaning up superseded images and old build cache (volumes/data are NOT touched)..."
  docker image prune -f >/dev/null 2>&1 || true                       # dangling (old versions of our images)
  docker builder prune -f --filter "until=168h" >/dev/null 2>&1 || true  # build cache older than 7 days
  docker system df || true
fi

log "stack is up in $(( $(date +%s) - START_TS ))s  ->  http://localhost:${NGINX_HTTP_PORT:-80}"

# ── 8. Stripe webhook listener ───────────────────────────────
if [ "$WITH_STRIPE" = 0 ]; then
  log "Stripe listener skipped (--no-stripe)."; exit 0
fi
if ! command -v stripe >/dev/null 2>&1; then
  warn "stripe CLI not found - payments webhooks won't be forwarded. Install it or use --no-stripe."; exit 0
fi
# Only a listener that forwards to our webhook counts. A bare `stripe listen` (or one
# started without --forward-to) prints events but never delivers them, so credits would
# not be added. Such listeners are left alone and ours is started next to them.
HOOK_PATH="api/payments/webhook"
if ps -eo args 2>/dev/null | grep "[s]tripe listen" | grep -- "--forward-to" | grep -q "$HOOK_PATH"; then
  log "Stripe listener already running and forwarding - not starting another."; exit 0
fi
if ps -eo args 2>/dev/null | grep -q "[s]tripe listen"; then
  warn "found a 'stripe listen' that does not forward to $HOOK_PATH (ignoring it) - starting one that does."
fi
log "starting Stripe webhook listener (Ctrl+C stops the listener only; containers keep running)..."
stripe listen --events checkout.session.completed --forward-to "localhost:${NGINX_HTTP_PORT:-80}/api/payments/webhook"
