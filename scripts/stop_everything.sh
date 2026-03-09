#!/bin/bash
PROJECT="foodapp-demo-2025"
echo "🛑 Stopping all Food App resources..."

gcloud compute instances list --project=$PROJECT \
  --format="value(name,zone)" 2>/dev/null | while read name zone; do
  if [ -n "$name" ]; then
    gcloud compute instances stop $name \
      --zone=$zone --project=$PROJECT --quiet
    echo "  Stopped VM: $name"
  fi
done

gcloud sql instances list --project=$PROJECT \
  --format="value(name)" 2>/dev/null | while read name; do
  if [ -n "$name" ]; then
    gcloud sql instances patch $name \
      --activation-policy=NEVER --project=$PROJECT --quiet
    echo "  Stopped SQL: $name"
  fi
done

gcloud container clusters list --project=$PROJECT \
  --format="value(name,location)" 2>/dev/null | while read name location; do
  if [ -n "$name" ]; then
    gcloud container clusters resize $name \
      --location=$location --node-pool=default-pool \
      --num-nodes=0 --project=$PROJECT --quiet
    echo "  Scaled down GKE: $name"
  fi
done

echo ""
echo "✅ Everything stopped! Costing ~$0/hour now"
