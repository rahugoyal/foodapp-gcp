#!/bin/zsh

ROOT_DIR="/Users/rahul/foodapp"
BACKEND_DIR="$ROOT_DIR/foodappbackend"

echo "Stopping AI agents & MCP server on :8009, :8010, and :8011..."
lsof -ti :8009 | xargs kill -9 2>/dev/null || true
lsof -ti :8010 | xargs kill -9 2>/dev/null || true
lsof -ti :8011 | xargs kill -9 2>/dev/null || true

echo "Stopping Docker backend services..."
docker compose -f "$BACKEND_DIR/docker-compose.yml" down 2>/dev/null || true

echo "ALL SERVERS STOPPED!"
