#!/bin/bash
PROJECT="foodapp-demo-2025"
echo "=== Food App Resources - $(date) ==="

echo ""
echo "--- VMs ---"
gcloud compute instances list --project=$PROJECT \
  --format="table(name,zone,status)" 2>/dev/null || echo "None"

echo ""
echo "--- Cloud SQL ---"
gcloud sql instances list --project=$PROJECT \
  --format="table(name,state)" 2>/dev/null || echo "None"

echo ""
echo "--- Redis ---"
gcloud redis instances list --project=$PROJECT \
  --region=asia-south1 \
  --format="table(name,state)" 2>/dev/null || echo "None"

echo ""
echo "--- GKE Clusters ---"
gcloud container clusters list --project=$PROJECT \
  --format="table(name,status,currentNodeCount)" 2>/dev/null || echo "None"

echo ""
echo "--- Cloud Run ---"
gcloud run services list --project=$PROJECT \
  --format="table(SERVICE,REGION)" 2>/dev/null || echo "None"

echo "==============================="
