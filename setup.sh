#!/bin/bash
set -e

echo "=== Pixora One-Time Setup ==="

# 1. Prompt for Stripe Keys
read -p "Enter Stripe Publishable Key (pk_test_...): " PK
read -p "Enter Stripe Secret Key (sk_test_...): " SK

# 2. Create .env if it doesn't exist
if [ ! -f .env ]; then
  cp .env.example .env
fi

# 3. Inject Keys into .env
sed -i "s|STRIPE_PUBLISHABLE_KEY=.*|STRIPE_PUBLISHABLE_KEY=$PK|" .env
sed -i "s|STRIPE_SECRET_KEY=.*|STRIPE_SECRET_KEY=$SK|" .env

# 4. Authenticate Stripe CLI (This generates the machine-specific webhook secret)
echo "--- Stripe CLI Login ---"
stripe login

# 5. Start Stripe listener to grab the new webhook secret
echo "--- Grabbing Webhook Secret ---"
stripe listen --events checkout.session.completed --forward-to localhost:80/api/payments/webhook > stripe_setup.log 2>&1 &
STRIPE_PID=$!
sleep 3
kill $STRIPE_PID

# 6. Extract the webhook secret and update .env
WH=$(grep -o 'whsec_[a-zA-Z0-9]*' stripe_setup.log | head -n 1)
if [ -n "$WH" ]; then
  sed -i "s|STRIPE_WEBHOOK_SECRET=.*|STRIPE_WEBHOOK_SECRET=$WH|" .env
  echo "Successfully configured .env with new webhook secret."
else
  echo "Error: Could not get webhook secret. Please run 'stripe listen' manually."
fi
rm stripe_setup.log

echo "Setup complete! Run 'make run' to start the app."
