#!/usr/bin/env bash
set -euo pipefail

PROJECT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
SERVICE_DIR="$PROJECT_DIR/pc-service"
PYTHON="$SERVICE_DIR/.venv/bin/python"

if [[ ! -x "$PYTHON" ]]; then
  echo "PC service environment not found."
  echo "Run: $SERVICE_DIR/install.sh"
  exit 1
fi

command -v adb >/dev/null 2>&1 || {
  echo "adb is required. Install Android platform-tools and put adb on PATH."
  exit 1
}

adb wait-for-device
adb reverse tcp:5577 tcp:5577
exec "$PYTHON" "$SERVICE_DIR/sensor_daemon.py"
