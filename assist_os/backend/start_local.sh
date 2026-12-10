#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
PYTHON="${PYTHON:-python3.12}"
command -v "$PYTHON" >/dev/null || { echo "Python 3.12 is required."; exit 1; }
command -v node >/dev/null || { echo "Node.js 22 or newer is required."; exit 1; }
NODE_MAJOR="$(node -p 'Number(process.versions.node.split(".")[0])')"
if (( NODE_MAJOR < 22 )); then
  echo "Node.js 22 or newer is required; found $(node --version)."
  exit 1
fi

FRONTEND_DIR="$(cd ../frontend && pwd)"
if [[ ! -x "$FRONTEND_DIR/node_modules/.bin/vite" ]]; then
  (cd "$FRONTEND_DIR" && npm ci)
fi
(cd "$FRONTEND_DIR" && npm run build)

if [[ ! -d .venv312 ]]; then "$PYTHON" -m venv .venv312; fi
source .venv312/bin/activate
python -m pip install -r requirements.txt
if [[ ! -f .env ]]; then
  cp .env.example .env
  python - <<'PY'
from pathlib import Path
import secrets
p = Path(".env")
s = p.read_text()
s = s.replace("AUTH_JWT_SECRET=change-me-to-64-char-random-secret", "AUTH_JWT_SECRET=" + secrets.token_hex(32))
s = s.replace("VAULT_MASTER_KEY=change-me-to-64-char-vault-master-key", "VAULT_MASTER_KEY=" + secrets.token_hex(32))
p.write_text(s)
PY
fi
python -m http.server 3000 --bind 127.0.0.1 --directory "$FRONTEND_DIR/dist" >/tmp/assist-os-ui.log 2>&1 &
UI_PID=$!
trap 'kill "$UI_PID" 2>/dev/null || true' EXIT INT TERM
sleep 1
if ! kill -0 "$UI_PID" 2>/dev/null; then
echo "Could not start the workstation on port 3000. See /tmp/assist-os-ui.log."
exit 1
fi
printf '\nASSIST OS API: http://127.0.0.1:8000\nAPI docs: http://127.0.0.1:8000/docs\nWorkstation: http://127.0.0.1:3000\n\n'
if python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=2)" >/dev/null 2>&1; then
  echo "An ASSIST OS API is already healthy on port 8000; reusing it."
  wait "$UI_PID"
  exit 0
fi
python -m uvicorn src.main:app --reload --host 127.0.0.1 --port 8000
