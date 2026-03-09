#!/bin/bash
PROJECT="foodapp-demo-2025"
echo "🚀 Starting all Food App resources..."

gcloud compute instances list --project=$PROJECT \
  --format="value(name,zone)" 2>/dev/null | while read name zone; do
  if [ -n "$name" ]; then
    gcloud compute instances start $name \
      --zone=$zone --project=$PROJECT --quiet
    echo "  Started VM: $name"
  fi
done

gcloud sql instances list --project=$PROJECT \
  --format="value(name)" 2>/dev/null | while read name; do
  if [ -n "$name" ]; then
    gcloud sql instances patch $name \
      --activation-policy=ALWAYS --project=$PROJECT --quiet
    echo "  Started SQL: $name"
  fi
done

echo ""
echo "✅ All resources started!"
