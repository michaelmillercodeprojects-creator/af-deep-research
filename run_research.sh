#!/usr/bin/env bash
# ============================================================
# Deep Research Engine — Standalone Launcher
# Double-click this file to start the application.
# ============================================================
set -e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

# Check for Python
if command -v python3 &>/dev/null; then
    PYTHON=python3
elif command -v python &>/dev/null; then
    PYTHON=python
else
    echo "ERROR: Python 3 is required but not found."
    echo "Install it from https://www.python.org/downloads/"
    read -rp "Press Enter to exit..."
    exit 1
fi

# Auto-install dependencies if needed
if ! "$PYTHON" -c "import litellm" 2>/dev/null; then
    echo "Installing dependencies (first run only)..."
    "$PYTHON" -m pip install -e . --quiet
fi

echo "Starting Deep Research Engine..."
"$PYTHON" run_research.py
