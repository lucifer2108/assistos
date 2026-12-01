#!/usr/bin/env bash
set -euo pipefail

echo "== ASSISTAI Phase 0 preflight =="

command -v docker >/dev/null || {
  echo "Docker is required. Install it using your distribution's supported package method."
  exit 1
}

docker compose version >/dev/null || {
  echo "Docker Compose is required."
  exit 1
}

mkdir -p "$HOME/assistai/phase0"
cd "$HOME/assistai/phase0"

echo "Place docker-compose.yml here, then run:"
echo "docker compose pull"
echo "docker compose up -d"
echo "docker compose ps"
echo
echo "After startup, verify:"
echo "Open WebUI: http://127.0.0.1:8080"
echo "n8n:         http://127.0.0.1:5678"
echo "Uptime Kuma: http://127.0.0.1:3001"
echo
echo "Do not expose these ports publicly until authentication and secure remote access are configured."
