#!/usr/bin/env bash
set -euo pipefail

SERVICE_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
PYTHON_BIN="${PYTHON:-python3}"

command -v "$PYTHON_BIN" >/dev/null 2>&1 || {
  echo "Python 3 is required."
  exit 1
}

"$PYTHON_BIN" -m venv "$SERVICE_DIR/.venv"
"$SERVICE_DIR/.venv/bin/python" -m pip install --upgrade pip
"$SERVICE_DIR/.venv/bin/python" -m pip install psutil nvidia-ml-py evdev Pillow PySide6

echo
echo "Installed PC Phone Hub Python packages in: $SERVICE_DIR/.venv"
echo "Start the sensor service from the project root with: ./start.sh"
echo "Start the SMS desktop client with: $SERVICE_DIR/.venv/bin/python $SERVICE_DIR/sms_gui.py"
