#!/bin/bash

for cmd in docker make stripe; do
  if ! command -v $cmd &> /dev/null; then
    echo "ERROR: $cmd is not installed."
    exit 1
  fi
done

# Create .env if it doesn't exist
if [ ! -f .env ]; then
  echo "Creating .env from .env.example and decoding keys..."
  cp .env.example .env
  
  # Decode Stripe Keys
  SK=$(grep "STRIPE_SECRET_KEY_B64=" .env | cut -d= -f2- | base64 -d)
  PK=$(grep "STRIPE_PUBLISHABLE_KEY_B64=" .env | cut -d= -f2- | base64 -d)
  WH=$(grep "STRIPE_WEBHOOK_SECRET_B64=" .env | cut -d= -f2- | base64 -d)
  
  sed -i "s|STRIPE_SECRET_KEY_B64=.*|STRIPE_SECRET_KEY=$SK|" .env
  sed -i "s|STRIPE_PUBLISHABLE_KEY_B64=.*|STRIPE_PUBLISHABLE_KEY=$PK|" .env
  sed -i "s|STRIPE_WEBHOOK_SECRET_B64=.*|STRIPE_WEBHOOK_SECRET=$WH|" .env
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
stripe listen --events checkout.session.completed --forward-to localhost:80/api/payments/webhook || true
