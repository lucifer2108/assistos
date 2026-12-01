#!/usr/bin/env bash
set -euo pipefail
CYAN='\033[0;36m'; GREEN='\033[0;32m'; YELLOW='\033[1;33m'; NC='\033[0m'
log(){ echo -e "${CYAN}[Sprint A]${NC} $1"; }
ok(){ echo -e "${GREEN}  ✓${NC} $1"; }
warn(){ echo -e "${YELLOW}  ⚠${NC} $1"; }

echo -e "\n${CYAN}ASSIST OS — Sprint A Installer${NC}\n"
cd "$(dirname "$0")/.."

log "1/5 — Virtual environment..."
[ ! -d "backend/venv" ] && python3.11 -m venv backend/venv && ok "venv created" || ok "venv exists"
source backend/venv/bin/activate
pip install --upgrade pip -q
pip install -r backend/requirements.txt -q
ok "Dependencies installed"

log "2/5 — Playwright..."
python -m playwright install chromium 2>/dev/null && ok "Playwright ready" || warn "Playwright skipped"

log "3/5 — .env config..."
if [ ! -f "backend/.env" ]; then
  cp backend/.env.example backend/.env
  JWT=$(python3 -c "import secrets; print(secrets.token_hex(32))")
  VAULT=$(python3 -c "import secrets; print(secrets.token_hex(32))")
  sed -i "s|AUTH_JWT_SECRET=.*|AUTH_JWT_SECRET=$JWT|" backend/.env
  sed -i "s|VAULT_MASTER_KEY=.*|VAULT_MASTER_KEY=$VAULT|" backend/.env
  ok ".env created with auto-generated secrets"
else
  ok ".env exists"
fi

log "4/5 — Services (Redis + Postgres)..."
if command -v docker &>/dev/null; then
  docker run -d --name assist_redis -p 6379:6379 redis:7-alpine 2>/dev/null || true
  docker run -d --name assist_postgres \
    -e POSTGRES_USER=postgres -e POSTGRES_PASSWORD=postgres \
    -e POSTGRES_DB=assist_os -p 5432:5432 postgres:16-alpine 2>/dev/null || true
  sleep 3; ok "Docker services started"
fi

log "5/5 — Migrations..."
cd backend
python -m alembic upgrade head 2>&1 | tail -3 && ok "Migrations applied" || warn "Check DB connection"
cd ..

echo -e "\n${GREEN}Sprint A ready!${NC}"
echo -e "Start: cd backend && uvicorn src.main:app --reload --port 8000"
echo -e "Docs:  http://localhost:8000/docs"
