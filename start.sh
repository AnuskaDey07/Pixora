#!/bin/bash

for cmd in docker make stripe; do
  if ! command -v $cmd &> /dev/null; then
    echo "ERROR: $cmd is not installed."
    exit 1
  fi
done

if [ ! -f .env ]; then
  echo "Creating .env from .env.example..."
  cp .env.example .env
fi

export XDG_CONFIG_HOME="$(pwd)/.stripe"

echo "Starting Docker containers..."
docker compose --profile ml up -d --build

echo "Waiting for API to be healthy..."
until [ "$(docker inspect -f '{{.State.Health.Status}}' pixora-api)" == "healthy" ]; do
  sleep 2
done

echo "Applying database migrations..."
docker compose exec api flask db upgrade

echo "Starting Stripe Webhook Listener..."
echo "⚠️ If this fails, run 'stripe login' in a new terminal."
stripe listen --events checkout.session.completed --forward-to localhost:80/api/payments/webhook || true
