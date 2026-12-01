#!/bin/bash
# ============================================================
# Omarchy Single-Machine Free & Offline-Capable AI Setup
# v2.5 Final Adaptive-Additive — September 2026
# ============================================================
#
# Philosophy:
#   Additive + Adaptive + Approval-driven
#
# Rules:
# - Never intentionally remove, disable, or overwrite existing functionality
# - Detect existing components first
# - New developments may be adopted when additive, compatible, and approved
# - Upgrades are treated as changes requiring approval
# - Existing configs are preserved; only extended where safe
# - Breaking or security-critical changes always require explicit approval
# - Unknown situations: stop and ask
# - Future reruns remain idempotent and additive
#
# Run: chmod +x omarchy-ai-setup-v2.5-final.sh && ./omarchy-ai-setup-v2.5-final.sh
# ============================================================

set -euo pipefail

# ------------------------------------------------------------
# Helpers
# ------------------------------------------------------------
approve() {
    local prompt="$1"
    echo ""
    echo "--------------------------------------------------"
    echo "APPROVAL REQUIRED"
    echo "$prompt"
    echo "--------------------------------------------------"
    read -r -p "Type 'yes' to continue, anything else to skip: " answer
    if [[ "$answer" != "yes" ]]; then
        echo "→ Skipped by user."
        return 1
    fi
    return 0
}

detect_and_report() {
    local name="$1"
    local check_cmd="$2"
    if eval "$check_cmd" >/dev/null 2>&1; then
        echo "  ✓ $name already present"
        return 0
    else
        echo "  ○ $name not detected"
        return 1
    fi
}

echo "======================================================"
echo "Omarchy Single-Machine Free & Offline-Capable AI Setup"
echo "v2.5 Final Adaptive-Additive"
echo "======================================================"
echo ""
echo "Philosophy: Additive + Adaptive + Approval-driven"
echo "Existing components are detected first."
echo "Changes that affect system state require explicit approval."
echo ""

# ------------------------------------------------------------
# Sanity check
# ------------------------------------------------------------
if ! command -v omarchy >/dev/null 2>&1; then
    echo "ERROR: 'omarchy' command not found."
    echo "This script is intended for a working Omarchy installation."
    exit 1
fi

# Optional Secure Boot warning
if command -v mokutil >/dev/null 2>&1; then
    if mokutil --sb-state 2>/dev/null | grep -qi "SecureBoot enabled"; then
        echo "WARNING: Secure Boot appears to be enabled."
        echo "          NVIDIA proprietary drivers may fail to load."
        echo ""
    fi
fi

# ------------------------------------------------------------
# Part 1: System Foundation & Drivers
# ------------------------------------------------------------
echo ">>> Part 1: System Foundation & Drivers"
echo "Detecting current state..."

detect_and_report "Docker" "command -v docker" || true
detect_and_report "NVIDIA GPU" "lspci | grep -qi nvidia" || true

if approve "Run system update and install/ensure Docker + optional NVIDIA drivers?

This section will:
- run omarchy update (upgrade)
- ensure Docker is available
- optionally install NVIDIA packages if a GPU is present
- rebuild initramfs if drivers are installed"; then

    echo "Running omarchy update (this is an upgrade action)..."
    omarchy update || echo "⚠️ omarchy update reported an issue — continuing."

    if lspci | grep -qi nvidia; then
        echo "NVIDIA GPU detected."
        echo "Proposed packages: nvidia-580xx-dkms nvidia-utils nvidia-settings"
        echo "Note: Some newer cards may prefer nvidia-open-dkms."
        if approve "Install/upgrade the NVIDIA packages listed above and rebuild initramfs?"; then
            if sudo pacman -S --needed nvidia-580xx-dkms nvidia-utils nvidia-settings; then
                sudo mkinitcpio -P || echo "⚠️ mkinitcpio reported an issue."
                echo "✅ NVIDIA packages processed. Reboot recommended after full script."
            else
                echo "⚠️ NVIDIA package installation reported an error. Continuing without claiming success."
            fi
        fi
    else
        echo "ℹ️ No NVIDIA GPU detected — skipping proprietary drivers."
    fi

    omarchy install app docker || echo "⚠️ Docker install reported an issue — continuing."
    omarchy install app lazydocker || echo "⚠️ lazydocker install reported an issue — continuing."
    mkdir -p ~/Work ~/Models ~/Datasets
    echo "✅ Part 1 complete."
else
    echo "→ Part 1 skipped."
fi
echo ""

# ------------------------------------------------------------
# Part 2: Local LLM Runtimes
# ------------------------------------------------------------
echo ">>> Part 2: Local LLM Runtimes (Ollama)"
echo "Detecting current state..."

detect_and_report "Ollama" "command -v ollama" || true
if [ -f /etc/systemd/system/ollama.service.d/override.conf ]; then
    echo "  ✓ Existing Ollama systemd override found (will be preserved)"
else
    echo "  ○ No Ollama systemd override present"
fi

if approve "Install/ensure Ollama and apply secure high-context settings (additive only)?

This section will:
- ensure Ollama is installed
- create a new systemd drop-in ONLY if none exists
- pull models based on detected RAM
- never overwrite an existing override.conf"; then

    omarchy install ai --ollama || echo "⚠️ Ollama install reported an issue — continuing."
    omarchy install ai --lm-studio 2>/dev/null || echo "LM Studio skipped (optional)."

    # Strictly additive systemd configuration
    sudo mkdir -p /etc/systemd/system/ollama.service.d

    if [ -f /etc/systemd/system/ollama.service.d/override.conf ]; then
        echo "  Existing Ollama override.conf found — leaving it untouched."
        echo "  Recommended settings (for reference only):"
        echo "    OLLAMA_HOST=127.0.0.1:11434"
        echo "    OLLAMA_CONTEXT_LENGTH=16384"
        echo "    OLLAMA_KEEP_ALIVE=-1 (optional, memory-intensive)"
    else
        KEEP_ALIVE_LINE='Environment="OLLAMA_KEEP_ALIVE=-1"'
        if approve "Also set OLLAMA_KEEP_ALIVE=-1 (models stay loaded indefinitely)?

This can increase RAM/VRAM usage. Recommended only if you have sufficient memory."; then
            :
        else
            KEEP_ALIVE_LINE='# Environment="OLLAMA_KEEP_ALIVE=-1"   # left disabled by user choice'
        fi

        sudo tee /etc/systemd/system/ollama.service.d/override.conf > /dev/null << EOF
[Service]
Environment="OLLAMA_HOST=127.0.0.1:11434"
Environment="OLLAMA_CONTEXT_LENGTH=16384"
Environment="OLLAMA_NUM_PARALLEL=1"
Environment="OLLAMA_FLASH_ATTENTION=1"
${KEEP_ALIVE_LINE}
EOF
        echo "  Created new Ollama override.conf (no previous override existed)."
    fi

    sudo systemctl daemon-reload || true
    sudo systemctl enable --now ollama 2>/dev/null || echo "⚠️ Could not enable ollama service yet (may need a moment after install)."
    sudo systemctl restart ollama 2>/dev/null || echo "⚠️ Could not restart ollama service yet."

    # Robust RAM detection (handles missing free, non-English locales, fractional GB)
    TOTAL_RAM=$(free -g 2>/dev/null | awk '/^Mem:/{print $2}' || echo "0")
    if ! [[ "$TOTAL_RAM" =~ ^[0-9]+$ ]]; then
        TOTAL_RAM=0
    fi
    echo "Detected RAM: ${TOTAL_RAM} GB"

    ollama pull qwen2.5-coder:1.5b || echo "⚠️ Failed to pull qwen2.5-coder:1.5b"
    ollama pull nomic-embed-text || echo "⚠️ Failed to pull nomic-embed-text"

    if [ "${TOTAL_RAM}" -ge 15 ]; then
        echo "Pulling 7B model (recommended for ≥16 GB)..."
        ollama pull qwen2.5-coder:7b || echo "⚠️ Failed to pull qwen2.5-coder:7b"
    else
        echo "Skipping 7B model (recommended for ≥16 GB RAM)."
    fi

    if [ "${TOTAL_RAM}" -ge 30 ]; then
        echo "Pulling 14B model (recommended for ≥32 GB)..."
        ollama pull qwen2.5-coder:14b || echo "⚠️ Failed to pull qwen2.5-coder:14b"
    else
        echo "Skipping 14B model (recommended for ≥32 GB RAM)."
    fi

    echo "✅ Ollama ready on 127.0.0.1:11434"
    echo "--- Verification ---"
    ollama list || true
    systemctl show ollama 2>/dev/null | grep -E 'OLLAMA_CONTEXT_LENGTH|OLLAMA_KEEP_ALIVE|OLLAMA_HOST' || true
else
    echo "→ Part 2 skipped."
fi
echo ""

# ------------------------------------------------------------
# Part 3: Free Coding Agents
# ------------------------------------------------------------
echo ">>> Part 3: Free Coding Agents"
echo "Detecting current agents..."

for agent in claude codex opencode agy copilot crush grok pi omp ori hermes; do
    detect_and_report "$agent" "command -v $agent" || true
done

if approve "Initialize / ensure coding agents and install OpenCode + Aider if needed?

This section will NOT change your existing default agent."; then

    for agent in claude codex opencode agy copilot crush grok pi omp ori hermes; do
        echo "  → Checking $agent..."
        timeout 8 "$agent" --version 2>/dev/null || true
    done

    omarchy install ai --opencode 2>/dev/null || curl -fsSL https://opencode.ai/install | bash

    # Additive OpenCode config
    mkdir -p ~/.config/opencode
    if [ ! -f ~/.config/opencode/config.json ]; then
        cat > ~/.config/opencode/config.json << 'EOF'
{
  "provider": "ollama",
  "model": "qwen2.5-coder:7b"
}
EOF
        echo "  Created OpenCode config."
    else
        echo "  Existing OpenCode config preserved."
    fi

    python -m pip install --user aider-install && aider-install

    npm install -g @google/gemini-cli 2>/dev/null || echo "Gemini CLI skipped."
    npm install -g miii-agent 2>/dev/null || echo "miii skipped."

    # Do NOT change the default agent — only report it
    echo "  Current default agent (left unchanged):"
    omarchy default agent 2>/dev/null || echo "  (could not query default agent)"

    echo "✅ Agents ready."
else
    echo "→ Part 3 skipped."
fi
echo ""

# ------------------------------------------------------------
# Part 4: In-Editor AI (Continue.dev)
# ------------------------------------------------------------
echo ">>> Part 4: VS Code + Continue.dev"
echo "Detecting current state..."

detect_and_report "VS Code / code" "command -v code" || true
detect_and_report "Continue.dev config" "[ -f ~/.continue/config.json ]" || true

if approve "Install/ensure VS Code + Continue.dev and create local model config only if missing?"; then
    omarchy install app vscode 2>/dev/null || true
    code --install-extension Continue.continue 2>/dev/null || true

    mkdir -p ~/.continue
    if [ ! -f ~/.continue/config.json ]; then
        cat > ~/.continue/config.json << 'EOF'
{
  "models": [
    {
      "title": "Qwen 2.5 Coder 7B (Local)",
      "provider": "ollama",
      "model": "qwen2.5-coder:7b"
    },
    {
      "title": "Qwen 2.5 Coder 1.5B (Autocomplete)",
      "provider": "ollama",
      "model": "qwen2.5-coder:1.5b"
    }
  ],
  "tabAutocompleteModel": {
    "title": "Qwen 2.5 Coder 1.5B",
    "provider": "ollama",
    "model": "qwen2.5-coder:1.5b"
  },
  "embeddingsProvider": {
    "provider": "ollama",
    "model": "nomic-embed-text"
  }
}
EOF
        echo "  Created Continue.dev config."
    else
        echo "  Existing Continue.dev config preserved."
    fi
    echo "✅ Continue.dev ready."
else
    echo "→ Part 4 skipped."
fi
echo ""

# ------------------------------------------------------------
# Part 5: Dictation
# ------------------------------------------------------------
echo ">>> Part 5: Local Dictation (Voxtype)"
echo "Detecting current state..."
detect_and_report "Voxtype" "command -v voxtype" || true

if approve "Install/ensure Voxtype dictation and optional enhance plugin?"; then
    omarchy install ai --dictation
    omarchy plugin add https://github.com/iamcheyan/omarchy-voxtype-enhance.git --enable 2>/dev/null || \
      echo "Voxtype Enhance skipped or already present."
    echo "✅ Dictation ready (Super + Ctrl + X)."
else
    echo "→ Part 5 skipped."
fi
echo ""

# ------------------------------------------------------------
# Part 6: Core Control Panels
# ------------------------------------------------------------
echo ">>> Part 6: Core Control Panels"
echo "Note: Third-party plugins are unsandboxed. Existing plugins will not be removed."

if approve "Install/ensure Local AI, Infomarchy, OmaRecall and optional cOMApilot panels?

Existing plugins are left in place. New ones are added only with approval."; then

    echo "  → Local AI..."
    omarchy plugin add https://github.com/0xSero/omarchy-local-ai --enable 2>/dev/null || \
      echo "    Local AI plugin add failed or already present."

    PLUGIN_DIR=$(find ~/.config/omarchy/plugins -maxdepth 2 -type d -name "*local-ai*" 2>/dev/null | head -1)
    if [ -n "$PLUGIN_DIR" ] && [ -f "$PLUGIN_DIR/bin/omarchy-install-ai-local" ]; then
        echo "    Running one-time Local AI setup..."
        "$PLUGIN_DIR/bin/omarchy-install-ai-local"
    fi

    echo "  → Infomarchy..."
    sudo pacman -S --needed bun 2>/dev/null || true
    omarchy plugin add https://github.com/nixfred/infomarchy.git --enable 2>/dev/null || \
      echo "    Infomarchy skipped."

    echo "  → OmaRecall..."
    omarchy plugin add https://github.com/wisangdg/omarecall.git --enable 2>/dev/null || \
      echo "    OmaRecall skipped."

    echo "  → cOMApilot (optional)..."
    omarchy plugin add https://github.com/Deunnis/cOMApilot.git --enable 2>/dev/null || \
      echo "    cOMApilot skipped."

    echo "✅ Core control panels processed."
else
    echo "→ Part 6 skipped."
fi
echo ""

# ------------------------------------------------------------
# Part 7: Offline Documentation
# ------------------------------------------------------------
echo ">>> Part 7: Offline Documentation"

if approve "Install/ensure mcp-server-omarchy (optional offline docs)?"; then
    npm install -g mcp-server-omarchy 2>/dev/null || echo "mcp-server-omarchy skipped."
    echo "✅ Offline docs ready (if package installed)."
else
    echo "→ Part 7 skipped."
fi
echo ""

# ------------------------------------------------------------
# Part 8: Essential Plugins
# ------------------------------------------------------------
echo ">>> Part 8: Essential Plugins"

if approve "Enable first-party plugins and optional community plugins?

Existing plugins are left enabled. New ones are added only with approval."; then

    omarchy plugin enable omarchy.weather 2>/dev/null || true
    omarchy plugin enable omarchy.tailscale 2>/dev/null || true
    omarchy plugin enable omarchy.notifications 2>/dev/null || true
    omarchy plugin enable omarchy.power 2>/dev/null || true

    # Wayfinder is not a pure Quickshell plugin (Arch package + service).
    # Left as optional documentation only to avoid silent failure.
    # See: https://github.com/asdecided/omarchy-wayfinder
    echo "  (Wayfinder left optional — install via its own package instructions if desired)"
    echo "✅ Plugins configured."
else
    echo "→ Part 8 skipped."
fi
echo ""

# ------------------------------------------------------------
# Part 9: Development Environment
# ------------------------------------------------------------
echo ">>> Part 9: Development Environment"
echo "Detecting current state..."
detect_and_report "mise" "command -v mise" || true
detect_and_report "Docker" "command -v docker" || true

if approve "Install/ensure full development environments and local Docker DBs?

Existing containers and toolchains are preserved."; then

    omarchy install development

    omarchy-install-dev-env python
    mise use -g python@3.12

    omarchy-install-dev-env node
    omarchy-install-dev-env bun
    omarchy-install-dev-env deno
    omarchy-install-dev-env rust
    omarchy-install-dev-env go
    omarchy-install-dev-env ruby
    omarchy-install-dev-env rails

    docker run -d --name pg-dev -e POSTGRES_PASSWORD=dev -p 127.0.0.1:5432:5432 postgres:16 2>/dev/null || \
      echo "  pg-dev already exists or failed (preserved)."
    docker run -d --name redis-dev -p 127.0.0.1:6379:6379 redis:7 2>/dev/null || \
      echo "  redis-dev already exists or failed (preserved)."

    echo "GitHub CLI auth is interactive and optional."
    if approve "Run 'gh auth login --web' now?"; then
        gh auth login --web
    fi
    echo "✅ Development environment ready."
else
    echo "→ Part 9 skipped."
fi
echo ""

# ------------------------------------------------------------
# Part 10: Apps & Webapps
# ------------------------------------------------------------
echo ">>> Part 10: Apps & Webapps"

if approve "Install/ensure Chromium, common webapps, Alacritty, Neovim and optional Spotify/Discord?"; then
    omarchy install app chromium
    omarchy webapp install "YouTube" https://youtube.com/
    omarchy webapp install "Google Maps" https://maps.google.com/
    omarchy webapp install "ChatGPT" https://chat.openai.com/
    omarchy webapp install "Claude" https://claude.ai/
    omarchy webapp install "GitHub" https://github.com/

    omarchy install app alacritty
    omarchy install app neovim
    omarchy install app spotify 2>/dev/null || true
    omarchy install app discord 2>/dev/null || true
    echo "✅ Apps ready."
else
    echo "→ Part 10 skipped."
fi
echo ""

# ------------------------------------------------------------
# Part 11: Theming & Automation Hooks (Non-mutating)
# ------------------------------------------------------------
echo ">>> Part 11: Theming & Hooks (Non-mutating)"

if approve "Set theme (if available) and install non-mutating notification hooks?

Existing hooks are preserved. New hooks only log/notify."; then

    if omarchy theme list 2>/dev/null | grep -qi gruvbox; then
        omarchy theme set gruvbox
        echo "  Theme set to gruvbox."
    else
        echo "  gruvbox theme not found — skipping."
    fi

    # Non-mutating hooks — only create if missing
    mkdir -p ~/.config/omarchy/hooks/post-update
    if [ ! -f ~/.config/omarchy/hooks/post-update/01-ai-notify.sh ]; then
        cat > ~/.config/omarchy/hooks/post-update/01-ai-notify.sh << 'HOOKEOF'
#!/bin/bash
# Non-mutating notification hook
echo "[$(date)] Omarchy update completed. Consider reviewing AI tools if needed." >> ~/.local/share/omarchy-hooks.log
HOOKEOF
        chmod +x ~/.config/omarchy/hooks/post-update/01-ai-notify.sh
        echo "  Created non-mutating post-update notification hook."
    else
        echo "  Existing post-update hook preserved."
    fi

    mkdir -p ~/.config/omarchy/hooks/desktop-startup
    if [ ! -f ~/.config/omarchy/hooks/desktop-startup/01-ai-status.sh ]; then
        cat > ~/.config/omarchy/hooks/desktop-startup/01-ai-status.sh << 'HOOKEOF'
#!/bin/bash
# Non-mutating status check only
if systemctl is-active --quiet ollama 2>/dev/null || systemctl --user is-active --quiet ollama 2>/dev/null; then
    echo "[$(date)] Ollama is active at desktop start." >> ~/.local/share/omarchy-hooks.log
else
    echo "[$(date)] Ollama is NOT active at desktop start (manual start may be needed)." >> ~/.local/share/omarchy-hooks.log
fi
HOOKEOF
        chmod +x ~/.config/omarchy/hooks/desktop-startup/01-ai-status.sh
        echo "  Created non-mutating desktop-startup status hook."
    else
        echo "  Existing desktop-startup hook preserved."
    fi
    echo "✅ Theme and hooks processed."
else
    echo "→ Part 11 skipped."
fi
echo ""

# ------------------------------------------------------------
# Part 12: Basic Security
# ------------------------------------------------------------
echo ">>> Part 12: Basic Security Hardening"

if approve "Configure UFW firewall (safer Tailscale-aware rules)?

This will:
- set default deny incoming / allow outgoing
- allow SSH only on tailscale0 if present
- otherwise ask before opening SSH
Existing rules are not removed; new rules are added."; then

    sudo pacman -S --needed ufw 2>/dev/null || true

    sudo ufw default deny incoming
    sudo ufw default allow outgoing

    if ip link show tailscale0 >/dev/null 2>&1; then
        echo "  Tailscale interface detected — allowing SSH only on tailscale0."
        sudo ufw allow in on tailscale0 to any port 22
        # Deliberately NOT allowing all traffic on tailscale0
    else
        echo "  No Tailscale interface detected."
        if approve "Allow SSH from anywhere (ufw allow ssh)?"; then
            sudo ufw allow ssh
        fi
    fi

    sudo ufw --force enable 2>/dev/null || true
    echo "Ollama remains bound only to 127.0.0.1."
    echo "✅ Basic firewall configured."
else
    echo "→ Part 12 skipped."
fi
echo ""

# ------------------------------------------------------------
# Part 13: Verification
# ------------------------------------------------------------
echo ">>> Part 13: Verification & Diagnostics"
echo ""

echo "--- Ollama Models ---"
ollama list 2>/dev/null || echo "  Ollama not running or not installed"

echo ""
echo "--- Context Window & Keep-Alive ---"
systemctl show ollama 2>/dev/null | grep -E 'OLLAMA_CONTEXT_LENGTH|OLLAMA_KEEP_ALIVE|OLLAMA_HOST' || \
  echo "  (OLLAMA environment variables not fully visible — check override if needed)"

echo ""
echo "--- Coding Agents ---"
for cmd in opencode aider gemini miii claude codex; do
    command -v "$cmd" &>/dev/null && echo "  ✅ $cmd" || echo "  ⚠️  $cmd missing"
done

echo ""
echo "--- Continue.dev ---"
code --list-extensions 2>/dev/null | grep -i continue && echo "  ✅ Continue.dev" || echo "  ⚠️  Continue.dev missing"

echo ""
echo "--- Dictation ---"
command -v voxtype &>/dev/null && echo "  ✅ Voxtype" || echo "  ⚠️  Voxtype missing"

echo ""
echo "--- Control Panels ---"
omarchy plugin list 2>/dev/null | grep -iE "local-ai|infomarchy|omarecall|comapilot" || true

echo ""
echo "--- Development Tools ---"
if command -v mise >/dev/null 2>&1; then
    mise --version 2>/dev/null || echo "  ✅ mise (version check failed)"
else
    echo "  ⚠️  mise missing"
fi
command -v docker >/dev/null 2>&1 && docker --version || echo "  ⚠️  docker missing"
command -v gh >/dev/null 2>&1 && gh --version || echo "  ⚠️  gh missing"
command -v nvim >/dev/null 2>&1 && nvim --version | head -1 || echo "  ⚠️  nvim missing"

echo ""
echo "======================================================"
echo "BASE SETUP COMPLETE (Parts 1-13)"
echo "======================================================"
echo ""

# ------------------------------------------------------------
# Part 14: Codex-First Automation (ADDITIVE + ADAPTIVE)
# ------------------------------------------------------------
echo ">>> Part 14: Codex-First Automation (Additive + Adaptive)"
echo "IMPORTANT: Existing components are preserved. This section only adds or upgrades with approval."

if approve "Install/update Codex CLI and create AssistAI workspace with adaptive safety rules?"; then
    mkdir -p "$HOME/.codex/backups"
    mkdir -p "$HOME/Work/AssistAI"
    mkdir -p "$HOME/Work/AssistAI/.codex"

    # Preserve existing Codex configuration
    if [ -f "$HOME/.codex/config.toml" ]; then
        cp "$HOME/.codex/config.toml" \
           "$HOME/.codex/backups/config.toml.$(date +%Y%m%d-%H%M%S).bak"
        echo "Existing Codex config backed up."
    fi

    if command -v npm >/dev/null 2>&1; then
        echo "Installing/updating OpenAI Codex CLI..."
        npm install -g @openai/codex@latest
    else
        echo "⚠️ npm is unavailable; Codex installation was not attempted."
    fi

    # Additive global Codex config
    if [ ! -f "$HOME/.codex/config.toml" ]; then
        cat > "$HOME/.codex/config.toml" <<'EOF'
# Codex configuration added by the Omarchy adaptive installer.
# Existing/user-specific configuration is never overwritten.
EOF
    fi

    # Adaptive AGENTS.md — only create if absent
    if [ ! -f "$HOME/Work/AssistAI/AGENTS.md" ]; then
        cat > "$HOME/Work/AssistAI/AGENTS.md" <<'EOF'
# AssistAI / Omarchy — Adaptive Codex Operating Instructions

You are helping me maintain a free/offline-capable AI development environment on Omarchy.

## Core Philosophy

Additive + Adaptive + Approval-driven.

- Never intentionally remove, disable, or overwrite existing functionality.
- New developments may be adopted, upgraded, or integrated when they are additive, compatible, and explicitly approved when they change system state.
- Existing components should be detected first.
- Upgrades should be treated as changes requiring approval — not prohibited outright.
- Breaking changes or security-critical updates: explain and ask.
- Unknown situations: stop rather than guess.

## Mandatory execution workflow

1. Detect the current environment first (packages, configs, agents, models, services).
2. Review the supplied script or request carefully.
3. Classify every consequential action.
4. Ask before any command that:
   - requires sudo
   - changes system state
   - installs / upgrades / removes system packages
   - changes services, firewall, GPU drivers, or /etc
   - performs potentially destructive operations
5. After every major section, verify and report status.
6. Do not silently continue after an important failure.

## Classification

- SAFE / READ-ONLY
- USER-LEVEL CHANGE
- SYSTEM-STATE CHANGE
- SUDO REQUIRED
- NETWORK / EXTERNAL INSTALLATION
- THIRD-PARTY
- UPGRADE
- POTENTIALLY DESTRUCTIVE / BREAKING

Explain consequential operations before execution.

## Additive & Adaptive rules

- Prefer additions, extensions, and compatibility layers.
- When a newer version or better tool appears: report it and ask whether to adopt/upgrade.
- When a tool is deprecated: do not automatically remove it; offer migration.
- When a new Omarchy feature or agent appears: detect and integrate if compatible.
- Existing configuration: preserve it; extend only where safe.
- Future reruns must remain idempotent and additive.

## Verification

After each major section report:

SECTION:
STATUS:
WHAT WAS DETECTED:
WHAT WAS INSTALLED / UPGRADED / PRESERVED:
VERIFICATION:
WARNINGS:
NEXT SECTION:

Never claim success without verification.

## Security

Never expose secrets, API keys, credentials, or tokens.
Never expose Ollama, Docker, or other services publicly without explicit authorization.
Treat third-party plugins as potentially untrusted.

## Local / offline-first

Prefer existing local Ollama models and local tools when appropriate, while preserving existing cloud-capable tools.
Clearly identify anything that requires Internet access or authentication.

## Final report

At completion report:

- Detected
- Installed / Upgraded
- Preserved
- Modified (with approval)
- Verified
- Warnings
- Manual Actions
- Next Step

## Most important rule

When uncertain: STOP.

Do not guess. Do not delete. Do not replace. Do not use sudo without asking.

Detect first, explain second, obtain approval when required, execute third, verify fourth.
EOF
        echo "  Created AssistAI AGENTS.md with adaptive safety rules."
    else
        echo "  Existing AssistAI AGENTS.md preserved."
    fi

    # MCP addition (idempotent)
    if command -v codex >/dev/null 2>&1; then
        if codex mcp list >/dev/null 2>&1; then
            if ! codex mcp list 2>/dev/null | grep -qi "openaiDeveloperDocs"; then
                codex mcp add openaiDeveloperDocs \
                    --url https://developers.openai.com/mcp \
                    || echo "⚠️ Developer Docs MCP was not added."
            else
                echo "Developer Docs MCP already present."
            fi
        fi
    fi

    # Additive helpers
    mkdir -p "$HOME/.local/bin"

    if [ ! -f "$HOME/.local/bin/assistai-codex" ]; then
        cat > "$HOME/.local/bin/assistai-codex" <<'EOF'
#!/usr/bin/env bash
set -euo pipefail
PROJECT="${ASSISTAI_PROJECT:-$HOME/Work/AssistAI}"
mkdir -p "$PROJECT"
cd "$PROJECT"
exec codex "$@"
EOF
        chmod +x "$HOME/.local/bin/assistai-codex"
    fi

    if [ ! -f "$HOME/.local/bin/assistai-code" ]; then
        cat > "$HOME/.local/bin/assistai-code" <<'EOF'
#!/usr/bin/env bash
set -euo pipefail
PROJECT="${ASSISTAI_PROJECT:-$HOME/Work/AssistAI}"
mkdir -p "$PROJECT"
cd "$PROJECT"
exec codex "$@"
EOF
        chmod +x "$HOME/.local/bin/assistai-code"
    fi

    # PATH addition (non-destructive)
    PATH_LINE='export PATH="$HOME/.local/bin:$PATH"'
    SHELL_RC="$HOME/.bashrc"
    [ "$(basename "${SHELL:-bash}")" = "zsh" ] && SHELL_RC="$HOME/.zshrc"

    if ! grep -Fqx "$PATH_LINE" "$SHELL_RC" 2>/dev/null; then
        {
            echo
            echo "# Added by Omarchy adaptive-additive installer"
            echo "$PATH_LINE"
        } >> "$SHELL_RC"
    fi

    echo "--- Codex Verification ---"
    command -v codex >/dev/null 2>&1 && codex --version || \
        echo "⚠️ Codex CLI not available yet."
    [ -f "$HOME/Work/AssistAI/AGENTS.md" ] && echo "✅ AGENTS.md present"
    echo "✅ Part 14 complete."
else
    echo "→ Part 14 skipped."
fi
echo ""

# ------------------------------------------------------------
# Part 15: Final Additive Verification
# ------------------------------------------------------------
echo ">>> Part 15: Final Additive Verification"

echo "--- Existing Components ---"
for cmd in ollama opencode aider gemini claude codex docker gh nvim; do
    if command -v "$cmd" >/dev/null 2>&1; then
        echo "  ✅ $cmd"
    else
        echo "  ⚠️ $cmd not currently available"
    fi
done

echo
echo "--- Codex ---"
command -v codex >/dev/null 2>&1 && codex --version || true

echo
echo "--- AssistAI Workspace ---"
echo "  $HOME/Work/AssistAI"

echo
echo "--- Adaptive-Additive Safety ---"
echo "  Existing setup sections retained: Parts 1-13"
echo "  Codex automation added: Part 14"
echo "  Final verification added: Part 15"
echo "  Ollama override: never overwritten if already present"
echo "  Hooks: non-mutating / notification only"
echo "  Default agent: left unchanged"
echo "  Philosophy: Additive + Adaptive + Approval-driven"

echo
echo "======================================================"
echo " v2.5 FINAL ADAPTIVE-ADDITIVE SETUP COMPLETE"
echo "======================================================"
echo
echo "After approval/authentication as required:"
echo "  exec \$SHELL"
echo "  assistai-code"
echo
echo "Recommended next steps:"
echo "  1. Reboot if NVIDIA drivers were installed."
echo "  2. Open Local AI, Infomarchy, and OmaRecall panels."
echo "  3. Run: assistai-code   (to use the adaptive Codex layer)"
echo "======================================================"
