#!/bin/zsh
set -e

ROOT_DIR="/Users/rahul/foodapp"
BACKEND_DIR="$ROOT_DIR/foodappbackend"
AGENTS_DIR="$ROOT_DIR/foodappagents"

echo "1/3 Starting Docker backend services..."
docker compose -f "$BACKEND_DIR/docker-compose.yml" up -d

echo "2/4 Starting Remote Restaurant A2A Agent on :8010..."
if ! lsof -i :8010 >/dev/null 2>&1; then
  (cd "$AGENTS_DIR" && nohup "$AGENTS_DIR/.venv/bin/uvicorn" restaurant_agent.main:app --host 0.0.0.0 --port 8010 \
    > /tmp/restaurant_agent.log 2>&1 &)
  echo "    Started (logs: /tmp/restaurant_agent.log)"
else
  echo "    Already running on :8010"
fi

echo "3/4 Starting Menu Streamable HTTP MCP Server on :8011..."
if ! lsof -i :8011 >/dev/null 2>&1; then
  (cd "$AGENTS_DIR" && nohup "$AGENTS_DIR/.venv/bin/python" -m menu_mcp_server.main \
    > /tmp/menu_mcp.log 2>&1 &)
  echo "    Started (logs: /tmp/menu_mcp.log)"
else
  echo "    Already running on :8011"
fi

sleep 1
echo "4/4 Starting Main Support Agent on :8009..."
if ! lsof -i :8009 >/dev/null 2>&1; then
  (cd "$AGENTS_DIR" && nohup "$AGENTS_DIR/.venv/bin/uvicorn" main:app --host 0.0.0.0 --port 8009 \
    > /tmp/foodappagents.log 2>&1 &)
  echo "    Started (logs: /tmp/foodappagents.log)"
else
  echo "    Already running on :8009"
fi

sleep 2
echo ""
echo "Setting up USB port forwarding (adb reverse) for connected Android device..."
ADB_BIN="$(command -v adb || echo "$HOME/Library/Android/sdk/platform-tools/adb")"
if [ -x "$ADB_BIN" ]; then
  "$ADB_BIN" reverse tcp:8081 tcp:8081 >/dev/null 2>&1 || true
  "$ADB_BIN" reverse tcp:8007 tcp:8007 >/dev/null 2>&1 || true
  "$ADB_BIN" reverse tcp:8009 tcp:8009 >/dev/null 2>&1 || true
  echo "    Forwarded ports 8081, 8007, 8009 -> 127.0.0.1 (if device connected)"
else
  echo "    adb not found — skipping USB port forwarding"
fi

echo ""
echo "Backend Gateway : http://localhost:8081/health"
echo "Support Agent   : http://localhost:8009/health"
echo "Admin Dashboard : http://localhost:8009/admin"
echo "Restaurant A2A  : http://localhost:8010/.well-known/agent.json"
echo "ALL SERVERS READY!"
