#!/bin/zsh
set -e

ROOT_DIR="/Users/rahul/foodapp"
BACKEND_DIR="$ROOT_DIR/foodappbackend"
AGENTS_DIR="$ROOT_DIR/foodappagents"

echo "1/3 Starting Docker backend services..."
docker compose -f "$BACKEND_DIR/docker-compose.yml" up -d

echo "2/3 Starting Remote Restaurant A2A Agent on :8010..."
if ! lsof -i :8010 >/dev/null 2>&1; then
  nohup "$AGENTS_DIR/.venv/bin/uvicorn" restaurant_agent.main:app --host 0.0.0.0 --port 8010 \
    > /tmp/restaurant_agent.log 2>&1 &
  echo "    Started (logs: /tmp/restaurant_agent.log)"
else
  echo "    Already running on :8010"
fi

echo "3/3 Starting Main Support Agent on :8009..."
if ! lsof -i :8009 >/dev/null 2>&1; then
  nohup "$AGENTS_DIR/.venv/bin/uvicorn" main:app --host 0.0.0.0 --port 8009 \
    > /tmp/foodappagents.log 2>&1 &
  echo "    Started (logs: /tmp/foodappagents.log)"
else
  echo "    Already running on :8009"
fi

sleep 2
echo ""
echo "Mac Wi-Fi IP: $(ipconfig getifaddr en0 2>/dev/null || ipconfig getifaddr en1 2>/dev/null || echo 'unknown')"
echo "Backend Gateway : http://localhost:8080/health"
echo "Support Agent   : http://localhost:8009/health"
echo "Admin Dashboard : http://localhost:8009/admin"
echo "Restaurant A2A  : http://localhost:8010/.well-known/agent.json"
echo "ALL SERVERS READY!"
