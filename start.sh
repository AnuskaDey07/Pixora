#!/bin/bash
set -e

for cmd in docker make stripe; do
  if ! command -v $cmd &> /dev/null; then
    echo "ERROR: $cmd is not installed."
    exit 1
  fi
done

if [ ! -f .env ]; then
  echo "Creating .env from .env.example..."
  cp .env.example .env
  
  # Decode the base64 keys automatically
  STRIPE_SECRET=$(grep "STRIPE_SECRET_KEY_B64=" .env | cut -d= -f2- | base64 -d)
  GROQ_KEY=$(grep "PLANNER_API_KEY_B64=" .env | cut -d= -f2- | base64 -d)
  
  sed -i "s|STRIPE_SECRET_KEY_B64=.*|STRIPE_SECRET_KEY=$STRIPE_SECRET|" .env
  sed -i "s|PLANNER_API_KEY_B64=.*|PLANNER_API_KEY=$GROQ_KEY|" .env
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
stripe listen --events checkout.session.completed --forward-to localhost:80/api/payments/webhook
