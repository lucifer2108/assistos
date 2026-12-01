#!/usr/bin/env bash
# ============================================================
# AssistAI / Omarchy Post-Setup Audit & Integration Test
# v1.0 — Adaptive + Additive + Approval-driven
#
# PURPOSE:
#   Run AFTER omarchy-ai-setup-v2.5-final.sh.
#
#   This script DOES NOT reinstall or remove the v2.5 setup.
#   It audits the complete environment, tests connections between
#   detected components, verifies local AI, agents, Docker,
#   networking, Codex, and common AssistAI services, then offers
#   explicitly approved recovery/start actions.
#
# SAFETY:
#   - Read-only diagnostics by default.
#   - No delete/uninstall/disable operations.
#   - Existing configs are never overwritten.
#   - Consequential recovery/start actions require approval.
#   - Unknown situations are reported instead of guessed.
# ============================================================

set -uo pipefail

VERSION="1.0"
TIMESTAMP="$(date '+%Y-%m-%d %H:%M:%S %Z')"
REPORT_DIR="${HOME}/Work/AssistAI/audit-reports"
REPORT_FILE="${REPORT_DIR}/audit-${TIMESTAMP// /_}"
REPORT_FILE="${REPORT_FILE//:/-}.log"

PASS=0
WARN=0
FAIL=0
SKIP=0

mkdir -p "$REPORT_DIR" 2>/dev/null || REPORT_DIR="$HOME"

# -----------------------------
# Output helpers
# -----------------------------
log() {
    printf '%s\n' "$*" | tee -a "$REPORT_FILE"
}

pass() {
    PASS=$((PASS+1))
    log "  [PASS] $*"
}

warn() {
    WARN=$((WARN+1))
    log "  [WARN] $*"
}

fail() {
    FAIL=$((FAIL+1))
    log "  [FAIL] $*"
}

skip() {
    SKIP=$((SKIP+1))
    log "  [SKIP] $*"
}

section() {
    log ""
    log "============================================================"
    log "$*"
    log "============================================================"
}

approve() {
    local prompt="$1"
    echo ""
    echo "--------------------------------------------------"
    echo "APPROVAL REQUIRED"
    echo "$prompt"
    echo "--------------------------------------------------"
    read -r -p "Type 'yes' to continue, anything else to skip: " answer
    [[ "$answer" == "yes" ]]
}

have() {
    command -v "$1" >/dev/null 2>&1
}

port_open() {
    local host="$1"
    local port="$2"

    if have nc; then
        nc -z -w 2 "$host" "$port" >/dev/null 2>&1
        return $?
    fi

    if have bash; then
        timeout 3 bash -c "</dev/tcp/${host}/${port}" >/dev/null 2>&1
        return $?
    fi

    return 2
}

http_check() {
    local url="$1"
    local expected="${2:-}"
    local body

    if ! have curl; then
        return 2
    fi

    body="$(curl -fsS --connect-timeout 3 --max-time 8 "$url" 2>/dev/null)" || return 1

    if [[ -n "$expected" ]]; then
        grep -qi "$expected" <<<"$body"
    else
        return 0
    fi
}

record_cmd() {
    local label="$1"
    shift
    log ""
    log ">>> $label"
    log "    Command: $*"
    "$@" >>"$REPORT_FILE" 2>&1
    local rc=$?
    log "    Exit code: $rc"
    return "$rc"
}

# -----------------------------
# Header
# -----------------------------
log "AssistAI / Omarchy Post-Setup Audit"
log "Version: $VERSION"
log "Started: $TIMESTAMP"
log "Host: $(hostname 2>/dev/null || echo unknown)"
log "User: ${USER:-unknown}"
log "Report: $REPORT_FILE"
log ""
log "Mode: READ-ONLY diagnostics first."
log "Recovery/start actions are never performed without approval."

# -----------------------------
# 0. Environment sanity
# -----------------------------
section "0. ENVIRONMENT SANITY"

if have omarchy; then
    pass "Omarchy command available"
else
    fail "Omarchy command not found — this audit targets an Omarchy system"
fi

if have bash; then
    pass "Bash available"
else
    fail "Bash unavailable"
fi

if have curl; then
    pass "curl available"
else
    warn "curl unavailable — HTTP connectivity tests will be limited"
fi

if have ss; then
    pass "ss available"
else
    warn "ss unavailable — listening-port diagnostics will be limited"
fi

# -----------------------------
# 1. v2.5 artifacts
# -----------------------------
section "1. V2.5 ARTIFACT AUDIT"

check_path() {
    local path="$1"
    local label="$2"

    if [[ -e "$path" ]]; then
        pass "$label: $path"
    else
        warn "$label missing: $path"
    fi
}

check_path "$HOME/Work/AssistAI" "AssistAI workspace"
check_path "$HOME/Work/AssistAI/AGENTS.md" "AssistAI AGENTS.md"
check_path "$HOME/.codex" "Codex directory"
check_path "$HOME/.codex/config.toml" "Codex config"
check_path "$HOME/.local/bin/assistai-codex" "assistai-codex helper"
check_path "$HOME/.local/bin/assistai-code" "assistai-code helper"
check_path "$HOME/.continue/config.json" "Continue config"
check_path "$HOME/.config/opencode/config.json" "OpenCode config"
check_path "$HOME/.config/omarchy/hooks/post-update/01-ai-notify.sh" "post-update hook"
check_path "$HOME/.config/omarchy/hooks/desktop-startup/01-ai-status.sh" "desktop-startup hook"

# -----------------------------
# 2. Core commands
# -----------------------------
section "2. CORE COMPONENT DETECTION"

CORE_CMDS=(
    "ollama"
    "docker"
    "opencode"
    "aider"
    "gemini"
    "miii"
    "claude"
    "codex"
    "gh"
    "nvim"
    "voxtype"
    "mise"
)

for cmd in "${CORE_CMDS[@]}"; do
    if have "$cmd"; then
        version="$("$cmd" --version 2>/dev/null | head -1 || true)"
        pass "$cmd detected${version:+ — $version}"
    else
        warn "$cmd not detected"
    fi
done

# -----------------------------
# 3. Network baseline
# -----------------------------
section "3. NETWORK BASELINE"

if have ip; then
    ip -brief addr >>"$REPORT_FILE" 2>&1 || true
    pass "Network interfaces inspected"
else
    warn "ip command unavailable"
fi

if have tailscale; then
    if tailscale status >>"$REPORT_FILE" 2>&1; then
        pass "Tailscale status command works"
    else
        warn "Tailscale installed but status query failed"
    fi
else
    warn "Tailscale not detected"
fi

if have ping; then
    if ping -c 1 -W 2 127.0.0.1 >/dev/null 2>&1; then
        pass "Loopback networking works"
    else
        fail "Loopback networking test failed"
    fi
fi

if have curl; then
    if curl -fsS --connect-timeout 3 --max-time 8 https://example.com >/dev/null 2>&1; then
        pass "Outbound HTTPS connectivity works"
    else
        warn "Outbound HTTPS connectivity unavailable"
    fi
fi

# -----------------------------
# 4. Listening ports
# -----------------------------
section "4. LISTENING PORT AUDIT"

if have ss; then
    log "--- Listening TCP sockets ---"
    ss -lntp 2>/dev/null | tee -a "$REPORT_FILE" || true
fi

PORTS=(
    "11434:Ollama"
    "8080:Open WebUI"
    "4000:LiteLLM"
    "6333:Qdrant"
    "6379:Redis"
    "8081:SearXNG"
    "5678:n8n"
    "6006:Phoenix"
    "8082:AIOPE Gateway"
    "8110:Gemini Voice Bridge"
    "5432:PostgreSQL"
)

for entry in "${PORTS[@]}"; do
    port="${entry%%:*}"
    name="${entry#*:}"

    if port_open 127.0.0.1 "$port"; then
        pass "$name reachable on localhost:$port"
    else
        rc=$?
        if [[ "$rc" == "2" ]]; then
            skip "Cannot test $name:$port — no TCP test utility available"
        else
            warn "$name not reachable on localhost:$port"
        fi
    fi
done

# -----------------------------
# 5. Ollama audit
# -----------------------------
section "5. OLLAMA / LOCAL AI AUDIT"

if have ollama; then
    if ollama list >>"$REPORT_FILE" 2>&1; then
        pass "Ollama CLI responds"
    else
        warn "Ollama CLI exists but daemon/API may not be available"
    fi

    if http_check "http://127.0.0.1:11434/api/tags"; then
        pass "Ollama HTTP API reachable"
    else
        warn "Ollama HTTP API not reachable"
    fi

    log "--- Ollama models ---"
    ollama list 2>/dev/null | tee -a "$REPORT_FILE" || true

    for model in "qwen2.5-coder:1.5b" "nomic-embed-text" "qwen2.5-coder:7b" "qwen2.5-coder:14b"; do
        if ollama list 2>/dev/null | awk 'NR>1 {print $1}' | grep -Fxq "$model"; then
            pass "Model present: $model"
        else
            warn "Model not present: $model (may be intentionally skipped by RAM policy)"
        fi
    done
else
    fail "Ollama CLI missing"
fi

if systemctl list-unit-files 2>/dev/null | grep -q '^ollama.service'; then
    if systemctl is-enabled ollama >/dev/null 2>&1; then
        pass "ollama.service enabled"
    else
        warn "ollama.service not enabled"
    fi

    if systemctl is-active --quiet ollama; then
        pass "ollama.service active"
    else
        warn "ollama.service inactive"
    fi

    if [[ -f /etc/systemd/system/ollama.service.d/override.conf ]]; then
        pass "Existing Ollama override detected"
        log "--- Ollama override (non-secret configuration only) ---"
        grep -E 'OLLAMA_HOST|OLLAMA_CONTEXT_LENGTH|OLLAMA_NUM_PARALLEL|OLLAMA_FLASH_ATTENTION|OLLAMA_KEEP_ALIVE' \
            /etc/systemd/system/ollama.service.d/override.conf 2>/dev/null | tee -a "$REPORT_FILE" || true
    else
        warn "No Ollama override.conf found"
    fi
fi

# -----------------------------
# 6. Docker audit
# -----------------------------
section "6. DOCKER / CONTAINER AUDIT"

if have docker; then
    if docker info >>"$REPORT_FILE" 2>&1; then
        pass "Docker daemon responds"
    else
        warn "Docker CLI exists but daemon is unavailable"
    fi

    log "--- Containers ---"
    docker ps -a --format 'table {{.Names}}\t{{.Status}}\t{{.Ports}}' 2>/dev/null | tee -a "$REPORT_FILE" || true

    for container in pg-dev redis-dev; do
        if docker inspect "$container" >/dev/null 2>&1; then
            if [[ "$(docker inspect -f '{{.State.Running}}' "$container" 2>/dev/null)" == "true" ]]; then
                pass "Container running: $container"
            else
                warn "Container exists but is stopped: $container"
            fi
        else
            warn "Container not found: $container"
        fi
    done
else
    warn "Docker not detected"
fi

# -----------------------------
# 7. Local DB connectivity
# -----------------------------
section "7. LOCAL DATABASE CONNECTIVITY"

if port_open 127.0.0.1 5432; then
    pass "PostgreSQL TCP endpoint reachable"
else
    warn "PostgreSQL endpoint not reachable on 127.0.0.1:5432"
fi

if port_open 127.0.0.1 6379; then
    pass "Redis TCP endpoint reachable"
else
    warn "Redis endpoint not reachable on 127.0.0.1:6379"
fi

# -----------------------------
# 8. Open WebUI / AssistAI stack
# -----------------------------
section "8. ASSISTAI / OPEN WEBUI STACK CONNECTIVITY"

declare -A URLS=(
    ["Open WebUI"]="http://127.0.0.1:8080/"
    ["LiteLLM"]="http://127.0.0.1:4000/"
    ["Qdrant"]="http://127.0.0.1:6333/"
    ["SearXNG"]="http://127.0.0.1:8081/"
    ["n8n"]="http://127.0.0.1:5678/"
    ["Phoenix"]="http://127.0.0.1:6006/"
    ["AIOPE Gateway"]="http://127.0.0.1:8082/"
    ["Gemini Voice Bridge"]="http://127.0.0.1:8110/"
)

for name in "${!URLS[@]}"; do
    url="${URLS[$name]}"
    if http_check "$url"; then
        pass "$name HTTP endpoint responds: $url"
    else
        warn "$name HTTP endpoint unavailable: $url"
    fi
done

# Specific API checks
if http_check "http://127.0.0.1:11434/api/tags"; then
    pass "Ollama API /api/tags"
fi

if http_check "http://127.0.0.1:6333/collections"; then
    pass "Qdrant API /collections"
fi

if http_check "http://127.0.0.1:4000/health"; then
    pass "LiteLLM /health"
else
    warn "LiteLLM /health unavailable (endpoint may differ)"
fi

# -----------------------------
# 9. Agent-to-Ollama connection
# -----------------------------
section "9. AGENT → LOCAL MODEL CONNECTION TEST"

if have ollama && http_check "http://127.0.0.1:11434/api/tags"; then
    TEST_MODEL=""
    for candidate in qwen2.5-coder:1.5b qwen2.5-coder:7b qwen2.5-coder:14b; do
        if ollama list 2>/dev/null | awk 'NR>1 {print $1}' | grep -Fxq "$candidate"; then
            TEST_MODEL="$candidate"
            break
        fi
    done

    if [[ -n "$TEST_MODEL" ]]; then
        log "Using detected local test model: $TEST_MODEL"
        payload='{"model":"'"$TEST_MODEL"'","prompt":"Reply with exactly: ASSISTAI-OLLAMA-OK","stream":false}'
        response="$(curl -fsS --connect-timeout 3 --max-time 60 \
            -H 'Content-Type: application/json' \
            -d "$payload" \
            http://127.0.0.1:11434/api/generate 2>/dev/null || true)"

        if grep -q "ASSISTAI-OLLAMA-OK" <<<"$response"; then
            pass "Ollama model inference test succeeded"
        elif [[ -n "$response" ]]; then
            warn "Ollama generated a response, but exact health phrase was not returned"
            log "    Response received: ${response:0:500}"
        else
            fail "Ollama inference test failed"
        fi
    else
        warn "No local Qwen coder model available for inference test"
    fi
else
    warn "Ollama API unavailable; agent/model connection test skipped"
fi

# -----------------------------
# 10. Codex audit
# -----------------------------
section "10. CODEX-FIRST AUTOMATION AUDIT"

if have codex; then
    pass "Codex CLI detected"
    codex --version 2>/dev/null | tee -a "$REPORT_FILE" || true

    if codex mcp list >>"$REPORT_FILE" 2>&1; then
        if codex mcp list 2>/dev/null | grep -qi "openaiDeveloperDocs"; then
            pass "OpenAI Developer Docs MCP detected"
        else
            warn "OpenAI Developer Docs MCP not detected"
        fi
    else
        warn "Codex MCP list command failed"
    fi
else
    warn "Codex CLI missing"
fi

if [[ -f "$HOME/Work/AssistAI/AGENTS.md" ]]; then
    if grep -q "Additive + Adaptive + Approval-driven" "$HOME/Work/AssistAI/AGENTS.md" && \
       grep -q "Never intentionally remove" "$HOME/Work/AssistAI/AGENTS.md"; then
        pass "AssistAI AGENTS.md safety rules verified"
    else
        warn "AssistAI AGENTS.md exists but expected safety rules were not fully detected"
    fi
fi

# -----------------------------
# 11. Continue / OpenCode config
# -----------------------------
section "11. CODING-TOOL INTEGRATION AUDIT"

if [[ -f "$HOME/.config/opencode/config.json" ]]; then
    if grep -qi '"provider"[[:space:]]*:[[:space:]]*"ollama"' "$HOME/.config/opencode/config.json"; then
        pass "OpenCode configured for Ollama"
    else
        warn "OpenCode config exists but Ollama provider was not detected"
    fi
fi

if [[ -f "$HOME/.continue/config.json" ]]; then
    if grep -qi '"provider"[[:space:]]*:[[:space:]]*"ollama"' "$HOME/.continue/config.json"; then
        pass "Continue.dev configured for Ollama"
    else
        warn "Continue config exists but Ollama provider was not detected"
    fi
fi

# -----------------------------
# 12. Firewall / remote-control readiness
# -----------------------------
section "12. FIREWALL / REMOTE-CONTROL READINESS"

if have ufw; then
    log "--- UFW status ---"
    sudo -n ufw status verbose >>"$REPORT_FILE" 2>&1
    rc=$?
    if [[ "$rc" == "0" ]]; then
        pass "UFW status readable without password"
    else
        warn "UFW exists but status requires sudo authentication or failed"
    fi
else
    warn "UFW not installed"
fi

if ip link show tailscale0 >/dev/null 2>&1; then
    pass "tailscale0 interface detected"
else
    warn "tailscale0 interface not detected"
fi

if have ssh; then
    pass "SSH client available"
fi

# -----------------------------
# 13. Service connection matrix
# -----------------------------
section "13. CONNECTION MATRIX"

log "Testing the local endpoints that commonly form the AssistAI path:"
log ""
log "  Android / remote client"
log "        ↓"
log "  AIOPE Gateway :8082"
log "        ↓"
log "  LiteLLM :4000"
log "        ↓"
log "  Ollama :11434"
log ""
log "  Open WebUI :8080 → Ollama / Qdrant / Redis"
log "  n8n :5678 → automation endpoints"
log "  SearXNG :8081 → search"
log "  Phoenix :6006 → observability"
log ""

# Connection tests based on localhost availability.
declare -A CONNECTIONS=(
    ["AIOPE→LiteLLM"]="8082:4000"
    ["LiteLLM→Ollama"]="4000:11434"
    ["OpenWebUI→Ollama"]="8080:11434"
    ["OpenWebUI→Qdrant"]="8080:6333"
    ["OpenWebUI→Redis"]="8080:6379"
    ["n8n→Ollama"]="5678:11434"
)

for name in "${!CONNECTIONS[@]}"; do
    pair="${CONNECTIONS[$name]}"
    src="${pair%%:*}"
    dst="${pair#*:}"

    if port_open 127.0.0.1 "$src" && port_open 127.0.0.1 "$dst"; then
        pass "$name — both endpoints reachable"
    else
        warn "$name — one or both endpoints unavailable"
    fi
done

log ""
log "NOTE: Local endpoint availability proves reachability, not application-level"
log "      credentials/authentication. Where APIs exist, dedicated API checks above"
log "      provide deeper validation."

# -----------------------------
# 14. Logs / errors
# -----------------------------
section "14. RECENT ERROR AUDIT"

if systemctl list-unit-files 2>/dev/null | grep -q '^ollama.service'; then
    log "--- Recent Ollama errors/warnings ---"
    journalctl -u ollama --since "30 min ago" --no-pager 2>/dev/null |
        grep -iE 'error|failed|fatal|panic|warn' |
        tail -80 | tee -a "$REPORT_FILE" || true
fi

if have docker; then
    log "--- Container states with non-running status ---"
    docker ps -a --format '{{.Names}}|{{.Status}}' 2>/dev/null |
        grep -vE 'Up |^$' | tee -a "$REPORT_FILE" || true
fi

if have systemctl; then
    log "--- Failed systemd units ---"
    systemctl --failed --no-legend 2>/dev/null | tee -a "$REPORT_FILE" || true
fi

# -----------------------------
# 15. Approved recovery/start phase
# -----------------------------
section "15. OPTIONAL APPROVED RECOVERY / START PHASE"

log "No recovery action has been performed automatically."

if approve "Start/restart detected local AI services that are installed but inactive?
This may change service state. Existing configurations are preserved."; then

    if have ollama && systemctl list-unit-files 2>/dev/null | grep -q '^ollama.service'; then
        if systemctl is-active --quiet ollama; then
            pass "Ollama already active — no restart needed"
        else
            if sudo systemctl enable --now ollama; then
                pass "Ollama started/enabled"
            else
                fail "Could not start Ollama"
            fi
        fi
    fi

    if have docker && docker info >/dev/null 2>&1; then
        for container in pg-dev redis-dev; do
            if docker inspect "$container" >/dev/null 2>&1; then
                if [[ "$(docker inspect -f '{{.State.Running}}' "$container" 2>/dev/null)" != "true" ]]; then
                    if docker start "$container" >/dev/null 2>&1; then
                        pass "Started existing container: $container"
                    else
                        fail "Could not start existing container: $container"
                    fi
                else
                    pass "Container already running: $container"
                fi
            fi
        done
    fi
else
    skip "Approved recovery/start phase skipped"
fi

# -----------------------------
# 16. Final recheck
# -----------------------------
section "16. FINAL RECHECK"

if have ollama && http_check "http://127.0.0.1:11434/api/tags"; then
    pass "Final Ollama API check"
else
    warn "Final Ollama API check failed"
fi

if have docker && docker info >/dev/null 2>&1; then
    pass "Final Docker daemon check"
else
    warn "Final Docker daemon check failed/unavailable"
fi

if [[ -f "$HOME/Work/AssistAI/AGENTS.md" ]]; then
    pass "Final AssistAI workspace check"
else
    warn "Final AssistAI AGENTS.md check failed"
fi

# -----------------------------
# Final report
# -----------------------------
section "FINAL AUDIT REPORT"

log "Audit completed: $(date '+%Y-%m-%d %H:%M:%S %Z')"
log ""
log "PASS: $PASS"
log "WARN: $WARN"
log "FAIL: $FAIL"
log "SKIP: $SKIP"
log ""
log "Report file:"
log "  $REPORT_FILE"
log ""
log "Interpretation:"
if [[ "$FAIL" -eq 0 ]]; then
    log "  No hard failures were detected by this audit."
else
    log "  Hard failures were detected. Review the report before declaring the setup healthy."
fi

if [[ "$WARN" -gt 0 ]]; then
    log "  Warnings remain. Some may be intentional because v2.5 conditionally installs components."
fi

log ""
log "IMPORTANT:"
log "  This audit never assumes that a listening port means full application integration."
log "  Application credentials, remote Android connectivity, and external APIs require"
log "  their own authenticated/end-to-end tests."
log ""
log "Next step:"
log "  Review this report and only then approve any additional recovery/configuration."
log "============================================================"

# Exit non-zero only for hard audit failures.
[[ "$FAIL" -eq 0 ]]
