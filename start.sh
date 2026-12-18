#!/usr/bin/env bash
# KSB Migration Platform - start on macOS / Linux
set -e
cd "$(dirname "$0")"
if [ ! -d .venv ]; then
  echo "Creating Python environment..."
  python3 -m venv .venv
fi
source .venv/bin/activate
python -m pip install --quiet --upgrade pip
python -m pip install --quiet -r requirements.txt
python run.py
