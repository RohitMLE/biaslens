#!/bin/bash
# BiasLens — start API + tunnel + auto-redeploy in one command

set -e

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
UI_DIR="$SCRIPT_DIR/biaslens-ui"
TUNNEL_LOG="/tmp/biaslens_tunnel.log"

echo "🚀 Starting BiasLens..."

# Activate venv
source "$SCRIPT_DIR/.venv/bin/activate"

# Kill any existing processes
pkill -f "run_api.py" 2>/dev/null && echo "  ✓ Killed old API" || true
pkill -f "nokey@localhost.run" 2>/dev/null && echo "  ✓ Killed old tunnel" || true
sleep 1

# Start API in background
echo "  ▶ Starting API..."
nohup python3 "$SCRIPT_DIR/run_api.py" > /tmp/biaslens_api.log 2>&1 &
API_PID=$!
echo "  ✓ API running (PID $API_PID)"

# Wait for API to be ready
echo "  ⏳ Waiting for API to be ready..."
for i in {1..30}; do
  if curl -s http://localhost:8000/health > /dev/null 2>&1; then
    echo "  ✓ API is ready!"
    break
  fi
  sleep 1
done

# Start tunnel and capture URL
echo "  ▶ Starting tunnel..."
rm -f "$TUNNEL_LOG"
ssh -o StrictHostKeyChecking=no -R 80:localhost:8000 nokey@localhost.run > "$TUNNEL_LOG" 2>&1 &
TUNNEL_PID=$!

# Wait for tunnel URL
echo "  ⏳ Waiting for tunnel URL..."
TUNNEL_URL=""
for i in {1..30}; do
  TUNNEL_URL=$(grep -o 'https://[a-z0-9]*\.lhr\.life' "$TUNNEL_LOG" 2>/dev/null | head -1)
  if [ -n "$TUNNEL_URL" ]; then
    break
  fi
  sleep 1
done

if [ -z "$TUNNEL_URL" ]; then
  echo "  ❌ Could not get tunnel URL. Check /tmp/biaslens_tunnel.log"
  exit 1
fi

echo "  ✓ Tunnel URL: $TUNNEL_URL"

# Update .env.production
echo "  ▶ Updating .env.production..."
echo "VITE_API_URL=$TUNNEL_URL" > "$UI_DIR/.env.production"
echo "  ✓ Updated .env.production"

# Build and deploy
echo "  ▶ Building UI..."
cd "$UI_DIR"
npm run build > /tmp/biaslens_build.log 2>&1
echo "  ✓ Build complete"

echo "  ▶ Deploying to Vercel..."
vercel deploy --prod --yes > /tmp/biaslens_deploy.log 2>&1
VERCEL_URL=$(grep "Aliased" /tmp/biaslens_deploy.log | grep -o 'https://[^ ]*' | head -1)
echo "  ✓ Deployed!"

echo ""
echo "=================================================="
echo "  ✅ BiasLens is LIVE!"
echo "  🌐 UI:  https://biaslens-ui.vercel.app"
echo "  🔌 API: $TUNNEL_URL"
echo "=================================================="
echo ""
echo "  API log:  tail -f /tmp/biaslens_api.log"
echo "  Tunnel:   tail -f /tmp/biaslens_tunnel.log"
echo ""
echo "  Press Ctrl+C to stop everything"

# Keep running and auto-restart tunnel if it drops
trap "echo '  Stopping...'; kill $API_PID $TUNNEL_PID 2>/dev/null; exit" INT TERM

while true; do
  sleep 30
  if ! kill -0 $TUNNEL_PID 2>/dev/null; then
    echo "  ⚠️  Tunnel dropped! Restarting..."
    rm -f "$TUNNEL_LOG"
    ssh -o StrictHostKeyChecking=no -R 80:localhost:8000 nokey@localhost.run > "$TUNNEL_LOG" 2>&1 &
    TUNNEL_PID=$!

    TUNNEL_URL=""
    for i in {1..30}; do
      TUNNEL_URL=$(grep -o 'https://[a-z0-9]*\.lhr\.life' "$TUNNEL_LOG" 2>/dev/null | head -1)
      if [ -n "$TUNNEL_URL" ]; then break; fi
      sleep 1
    done

    if [ -n "$TUNNEL_URL" ]; then
      echo "VITE_API_URL=$TUNNEL_URL" > "$UI_DIR/.env.production"
      cd "$UI_DIR" && npm run build > /tmp/biaslens_build.log 2>&1
      vercel deploy --prod --yes > /tmp/biaslens_deploy.log 2>&1
      echo "  ✅ Tunnel restarted: $TUNNEL_URL"
    fi
  fi
done
