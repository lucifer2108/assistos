#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
PYTHON="${PYTHON:-python3.12}"
command -v "$PYTHON" >/dev/null || { echo "Python 3.12 is required."; exit 1; }
if [[ ! -d .venv ]]; then "$PYTHON" -m venv .venv; fi
source .venv/bin/activate
python -m pip install --upgrade pip
pip install -r requirements.txt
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
python -m http.server 3000 --directory ../frontend/dist >/tmp/assist-os-ui.log 2>&1 &
UI_PID=$!
trap 'kill "$UI_PID" 2>/dev/null || true' EXIT
printf '\nASSIST OS API: http://127.0.0.1:8000\nAPI docs: http://127.0.0.1:8000/docs\nWorkstation: http://127.0.0.1:3000\n\n'
exec python -m uvicorn src.main:app --reload --host 127.0.0.1 --port 8000
