#!/bin/zsh

ROOT_DIR="/Users/rahul/foodapp"
BACKEND_DIR="$ROOT_DIR/foodappbackend"

echo "Stopping AI agents on :8009 and :8010..."
lsof -ti :8009 | xargs kill -9 2>/dev/null || true
lsof -ti :8010 | xargs kill -9 2>/dev/null || true

echo "Stopping Docker backend services..."
docker compose -f "$BACKEND_DIR/docker-compose.yml" down 2>/dev/null || true

echo "ALL SERVERS STOPPED!"
