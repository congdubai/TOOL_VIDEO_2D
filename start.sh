#!/usr/bin/env bash
set -euo pipefail

cd "$(dirname "$0")"

# Chọn Python (ưu tiên D:/Python311/python.exe trên Windows nếu có)
if [ -x "/d/Python311/python.exe" ]; then
  PY="/d/Python311/python.exe"
elif command -v python3 >/dev/null 2>&1; then
  PY="python3"
else
  PY="python"
fi

# Build React UI nếu chưa có web/dist
if [ ! -d "web/dist" ]; then
  echo "[START] Chưa có web/dist, đang build giao diện React..."
  (cd web && npm install && npm run build)
fi

URL="http://127.0.0.1:8000"
echo "[START] Khởi động TOOL_VIDEO_2D V3 Studio tại $URL ..."

# Tự mở trình duyệt sau 1.5 giây
(
  sleep 1.5
  if command -v cmd.exe >/dev/null 2>&1; then
    cmd.exe /c start chrome "$URL" >/dev/null 2>&1 || cmd.exe /c start "" "$URL" >/dev/null 2>&1 || true
  elif command -v xdg-open >/dev/null 2>&1; then
    xdg-open "$URL" >/dev/null 2>&1 || true
  elif command -v open >/dev/null 2>&1; then
    open "$URL" >/dev/null 2>&1 || true
  fi
) &

exec "$PY" api_server.py

