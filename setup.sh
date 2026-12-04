#!/bin/bash
echo "Installing system dependencies (requires sudo)..."
sudo apt-get update
sudo apt-get install -y make docker.io docker-compose curl

echo "Installing Stripe CLI..."
curl -fsSL https://cli.stripe.com/install.sh | sh

echo "Starting Pixora..."
./start.sh
