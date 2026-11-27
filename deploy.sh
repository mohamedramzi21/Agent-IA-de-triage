#!/bin/bash
# ─────────────────────────────────────────────────────────────
# Legacy Google Cloud deploy script.
# The default Render deployment is configured in render.yaml.
# This script remains available only for the optional Google Cloud backend.
# ─────────────────────────────────────────────────────────────

set -e

PROJECT_ID=$(gcloud config get-value project)
REGION="us-central1"
BUGGY_SERVICE="payment-api"

echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
echo "  Project : $PROJECT_ID"
echo "  Region  : $REGION"
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"

echo ""
echo "▶ Enabling required APIs..."
gcloud services enable \
  run.googleapis.com \
  logging.googleapis.com \
  --project="$PROJECT_ID" \
  --quiet

echo ""
echo "▶ Deploying $BUGGY_SERVICE to Cloud Run..."
gcloud run deploy "$BUGGY_SERVICE" \
  --source ./buggy-service \
  --region "$REGION" \
  --allow-unauthenticated \
  --project "$PROJECT_ID" \
  --quiet

BUGGY_URL=$(gcloud run services describe "$BUGGY_SERVICE" \
  --region "$REGION" \
  --project "$PROJECT_ID" \
  --format "value(status.url)")

echo ""
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
echo "  ✓ Done: $BUGGY_URL"
echo "  → See README.md for next steps"
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
