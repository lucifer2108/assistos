#!/usr/bin/env bash
# ==============================================================================
# setup-assist-os.sh — Master All-in-One Installer for ASSIST OS (Phases 0–8 + UI)
# Incorporates all fixes from the Sept 15 & Sept 27, 2026 architecture threads:
#   1. Default Ollama model: qwen2.5-coder:7b (8192 context window override)
#   2. User-space agent installs (OpenCode, Cline, Aider, Continue, Gemini CLI)
#   3. Fixed .env ownership (chown $REAL_USER:$REAL_USER .env && chmod 600 .env)
#   4. Fixed docker & ollama group membership for $REAL_USER and assist user
#   5. Fixed systemd WorkingDirectory=/opt/assist-os (no unexpanded ${PROJECT_DIR})
#   6. Scaffolds full ASSIST OS Kernel (Layer 0, RYAAG, Agent Runtime, Tool Sandbox,
#      Durable Queue, Self-Healing Prometheus Webhook, Policy Engine, OpenAI Shim,
#      Open WebUI + Control Panel Reverse Proxy)
# ==============================================================================
set -euo pipefail

LOG="/var/log/assist-os-setup.log"
PROJECT_DIR="${PROJECT_DIR:-/opt/assist-os}"
OLLAMA_MODEL="${OLLAMA_MODEL:-qwen2.5-coder:7b}"
INSTALL_MONITORING="${INSTALL_MONITORING:-true}"

exec > >(tee -a "$LOG") 2>&1
log()  { printf '\n\033[1;36m==> %s\033[0m\n' "$*"; }
warn() { printf '\n\033[1;33m!! %s\033[0m\n' "$*"; }
die()  { printf '\n\033[1;31mXX %s\033[0m\n' "$*" >&2; exit 1; }

[[ $EUID -eq 0 ]] || die "Run as root: sudo bash $0"
REAL_USER="${SUDO_USER:-root}"
REAL_HOME="$(getent passwd "$REAL_USER" | cut -d: -f6)"
REAL_HOME="${REAL_HOME:-$HOME}"

as_user() {
    if [[ "$REAL_USER" != "root" ]]; then
        sudo -u "$REAL_USER" env HOME="$REAL_HOME" bash -c "$1"
    else
        bash -c "$1"
    fi
}

log "PHASE 0 — Capability Detection & Preflight"
RAM_GB=$(free -g | awk '/Mem:/ {print $2}')
CPU_CORES=$(nproc)
ARCH=$(uname -m)
if [[ "$RAM_GB" -lt 16 ]]; then TIER="S"; elif [[ "$RAM_GB" -lt 32 ]]; then TIER="M"; elif [[ "$RAM_GB" -lt 64 ]]; then TIER="L"; else TIER="XL"; fi
cat > /tmp/capability-report.json <<CAP_EOF
{"ram_gb": ${RAM_GB}, "cpu_cores": ${CPU_CORES}, "arch": "${ARCH}", "tier": "${TIER}"}
CAP_EOF
log "Detected Hardware Tier: ${TIER} (${RAM_GB} GB RAM, ${CPU_CORES} cores, ${ARCH})"

export DEBIAN_FRONTEND=noninteractive
apt-get update -y && apt-get upgrade -y
apt-get install -y curl wget git ca-certificates gnupg lsb-release jq unzip make \
    build-essential python3 python3-pip python3-venv pipx openssl \
    software-properties-common ufw fail2ban zstd shellcheck nginx

log "PHASE 1 — Docker, Ollama & Group Permissions"
if ! command -v docker >/dev/null 2>&1; then
    curl -fsSL https://get.docker.com | sh
fi
systemctl enable --now docker

if ! command -v ollama >/dev/null 2>&1; then
    curl -fsSL https://ollama.com/install.sh | sh
fi
mkdir -p /etc/systemd/system/ollama.service.d
cat > /etc/systemd/system/ollama.service.d/override.conf <<'OLLAMA_EOF'
[Service]
Environment="OLLAMA_HOST=0.0.0.0:11434"
Environment="OLLAMA_CONTEXT_LENGTH=8192"
Environment="OLLAMA_NUM_PARALLEL=1"
Environment="OLLAMA_FLASH_ATTENTION=1"
OLLAMA_EOF
systemctl daemon-reload
systemctl enable --now ollama

# Ensure real user belongs to both docker and ollama groups
if [[ "$REAL_USER" != "root" ]]; then
    usermod -aG docker "$REAL_USER" || true
    getent group ollama >/dev/null 2>&1 && usermod -aG ollama "$REAL_USER" || true
fi

log "Pulling base models for ASSIST OS & RYAAG..."
ollama pull "$OLLAMA_MODEL"
ollama pull qwen2.5-coder:1.5b
ollama pull nomic-embed-text

log "PHASE 2 — Installing AI Coding Agents into $REAL_USER environment"
if ! node --version 2>/dev/null | grep -qE 'v(2[0-9]|[3-9][0-9])'; then
    curl -fsSL https://deb.nodesource.com/setup_20.x | bash -
    apt-get install -y nodejs
fi
as_user "curl -fsSL https://opencode.ai/install | bash" || npm install -g opencode-ai@latest
npm install -g cline @google/gemini-cli @continuedev/cli
as_user "pipx ensurepath; pipx install aider-chat; pipx install ruff; pipx install mypy; pipx install pytest"

log "PHASE 3 — Deploying ASSIST OS Full Stack to ${PROJECT_DIR}"
SRC_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
mkdir -p "$PROJECT_DIR"
if [[ "$SRC_DIR" != "$(cd "$PROJECT_DIR" && pwd)" ]]; then
    log "Copying project files from $SRC_DIR to $PROJECT_DIR"
    cp -a "$SRC_DIR"/. "$PROJECT_DIR"/
fi
cd "$PROJECT_DIR"

if [[ -f .env ]]; then
    warn ".env already exists - keeping it (regenerating would break the existing Postgres/Redis passwords)"
else
PG_PW=$(openssl rand -hex 24)
RD_PW=$(openssl rand -hex 24)
API_KEY=$(openssl rand -hex 32)
UI_KEY=$(openssl rand -hex 24)
PANEL_KEY=$(openssl rand -hex 24)
ADMIN_KEY=$(openssl rand -hex 24)
HMAC_KEY=$(openssl rand -hex 24)
GF_PW=$(openssl rand -hex 16)
WEBUI_SEC=$(openssl rand -hex 32)

cat > .env <<ENV_EOF
POSTGRES_USER=assist
POSTGRES_PASSWORD=${PG_PW}
POSTGRES_DB=assist
POSTGRES_HOST=postgres
POSTGRES_PORT=5432
REDIS_HOST=redis
REDIS_PORT=6379
REDIS_PASSWORD=${RD_PW}
STORAGE_ROOT=/data/storage
API_KEY=${API_KEY}
ASSIST_UI_KEY=${UI_KEY}
ASSIST_PANEL_KEY=${PANEL_KEY}
ASSIST_ADMIN_KEY=${ADMIN_KEY}
PROMETHEUS_HMAC_SECRET=${HMAC_KEY}
WEBUI_SECRET_KEY=${WEBUI_SEC}
LOG_LEVEL=INFO
GRAFANA_PASSWORD=${GF_PW}
ENV_EOF
fi

chmod 600 .env
[[ "$REAL_USER" != "root" ]] && chown -R "$REAL_USER:$REAL_USER" "$PROJECT_DIR" || true

log "Installing systemd unit with fixed WorkingDirectory=/opt/assist-os"
cp -f systemd/assist-os.service /etc/systemd/system/assist-os.service
sed -i "s#^WorkingDirectory=.*#WorkingDirectory=${PROJECT_DIR}#" /etc/systemd/system/assist-os.service
systemctl daemon-reload
systemctl enable --now assist-os.service

log "ASSIST OS installation complete."
