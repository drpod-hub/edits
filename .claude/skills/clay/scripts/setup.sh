#!/usr/bin/env bash
# Install Blender's Python module in a venv. Usage: bash setup.sh [venv_dir]
set -euo pipefail
VENV="${1:-$HOME/.clay-venv}"
command -v ffmpeg >/dev/null || { echo "ffmpeg missing: apt-get install -y ffmpeg"; exit 1; }
PY=python3
for v in 3.13 3.11; do command -v python$v >/dev/null && { PY=python$v; break; }; done
[ -x "$VENV/bin/python" ] || "$PY" -m venv "$VENV"
"$VENV/bin/pip" install -q bpy numpy pillow
"$VENV/bin/python" -c "import bpy; print('bpy', bpy.app.version_string, 'ready in', '$VENV')"
