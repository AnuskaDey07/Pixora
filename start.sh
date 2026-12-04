#!/bin/bash
set -e

if [ ! -f .env ]; then
  echo "Error: .env not found. Please run 'make setup' first."
  exit 1
fi

echo "Starting Docker containers..."
docker compose --profile ml up -d --build

echo "Waiting for API to be healthy..."
until [ "$(docker inspect -f '{{.State.Health.Status}}' pixora-api)" == "healthy" ]; do
  sleep 2
done

echo "Applying database migrations..."
docker compose exec api flask db upgrade

echo "Starting Stripe Webhook Listener..."
stripe listen --events checkout.session.completed --forward-to localhost:80/api/payments/webhook
