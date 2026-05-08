#!/bin/bash
# Project Healer — start script
set -e

echo "⚕ Project Healer — Starting"
echo ""

# Check for .env
if [ ! -f .env ]; then
  echo "ERROR: .env not found. Copy .env.example to .env and fill in your keys."
  exit 1
fi

# Install dependencies if needed
echo "→ Installing dependencies..."
pip install -r requirements.txt --quiet

# Set up GitHub repo (only needed once)
if [ "$1" == "--setup-github" ]; then
  echo "→ Setting up GitHub repo..."
  python setup_github.py
fi

# Start API server
echo ""
echo "→ Starting Healer API on http://localhost:8000"
echo "→ Open ui/index.html in your browser"
echo ""
uvicorn api.main:app --reload --host 0.0.0.0 --port 8000
