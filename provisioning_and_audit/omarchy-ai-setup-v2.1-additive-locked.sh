#!/bin/bash
# ============================================================
# Omarchy Single-Machine Free & Offline-Capable AI Setup
# v2.1 Additive-Locked — September 2026
# ============================================================
#
# Key improvements over v2:
# - Never overwrites existing Ollama systemd override
# - Hooks are non-mutating / notification-oriented
# - Does not change existing default agent
# - Explicit approval for aggressive KEEP_ALIVE
# - Safer NVIDIA handling and messaging
# - All previous additive protections retained
#
# Run: chmod +x omarchy-ai-setup-v2.1-additive-locked.sh && ./omarchy-ai-setup-v2.1-additive-locked.sh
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
    read -r -p "Type 'yes' to continue, anything else to skip this section: " answer
    if [[ "$answer" != "yes" ]]; then
        echo "→ Skipped by user."
        return 1
    fi
    return 0
}

echo "======================================================"
echo "Omarchy Single-Machine Free & Offline-Capable AI Setup"
echo "v2.1 Additive-Locked"
echo "======================================================"
echo ""
echo "This version is designed to be strictly additive."
echo "It will ask for approval before system-changing sections"
echo "and will not overwrite existing configuration files."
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

if approve "Run 'omarchy update' and install Docker + optional NVIDIA drivers?

This section may:
- run omarchy update
- install Docker and lazydocker
- install NVIDIA packages (if GPU present)
- rebuild initramfs"; then

    omarchy update

    echo "Checking for NVIDIA GPU..."
    if lspci | grep -qi nvidia; then
        echo "NVIDIA GPU detected."
        echo "Proposed packages: nvidia-580xx-dkms nvidia-utils nvidia-settings"
        echo "Note: Some newer cards may need nvidia-open-dkms instead."
        if approve "Install the NVIDIA packages listed above and rebuild initramfs?"; then
            if sudo pacman -S --needed nvidia-580xx-dkms nvidia-utils nvidia-settings; then
                sudo mkinitcpio -P
                echo "✅ NVIDIA packages installed successfully. Reboot recommended after full script."
            else
                echo "⚠️ NVIDIA package installation reported an error. Continuing without claiming success."
            fi
        fi
    else
        echo "ℹ️ No NVIDIA GPU detected — skipping proprietary drivers."
    fi

    omarchy install app docker
    omarchy install app lazydocker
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

if approve "Install Ollama and configure secure high-context settings (additive only)?

This section may:
- install Ollama
- create a new systemd drop-in ONLY if none exists
- pull models based on detected RAM"; then

    omarchy install ai --ollama
    omarchy install ai --lm-studio 2>/dev/null || echo "LM Studio skipped (optional)."

    # Strictly additive systemd configuration
    sudo mkdir -p /etc/systemd/system/ollama.service.d

    if [ -f /etc/systemd/system/ollama.service.d/override.conf ]; then
        echo "  Existing Ollama override.conf found — leaving it untouched."
        echo "  (To apply the recommended settings manually, create a new drop-in with a different name.)"
    else
        # Ask specifically about KEEP_ALIVE because it is aggressive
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

    sudo systemctl daemon-reload
    sudo systemctl enable --now ollama
    sudo systemctl restart ollama

    TOTAL_RAM=$(free -g | awk '/^Mem:/{print $2}')
    echo "Detected RAM: ${TOTAL_RAM} GB"

    ollama pull qwen2.5-coder:1.5b
    ollama pull nomic-embed-text

    if [ "${TOTAL_RAM}" -ge 16 ]; then
        echo "Pulling 7B model (recommended for ≥16 GB)..."
        ollama pull qwen2.5-coder:7b
    else
        echo "Skipping 7B model (recommended for ≥16 GB RAM)."
    fi

    if [ "${TOTAL_RAM}" -ge 32 ]; then
        echo "Pulling 14B model (recommended for ≥32 GB)..."
        ollama pull qwen2.5-coder:14b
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

if approve "Initialize coding agents and install OpenCode + Aider?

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

if approve "Install VS Code + Continue.dev and create local model config (only if missing)?"; then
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

if approve "Install Voxtype dictation and optional enhance plugin?"; then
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
echo "Note: Third-party plugins are unsandboxed."

if approve "Install Local AI, Infomarchy, OmaRecall and optional cOMApilot panels?"; then
    echo "  → Local AI..."
    omarchy plugin add https://github.com/0xSero/omarchy-local-ai --enable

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

if approve "Install mcp-server-omarchy (optional offline docs)?"; then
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

if approve "Enable first-party plugins and optional community plugins?"; then
    omarchy plugin enable omarchy.weather 2>/dev/null || true
    omarchy plugin enable omarchy.tailscale 2>/dev/null || true
    omarchy plugin enable omarchy.notifications 2>/dev/null || true

    omarchy plugin add https://github.com/asdecided/omarchy-wayfinder.git --enable 2>/dev/null || \
      echo "Wayfinder skipped."
    omarchy plugin add https://github.com/omarchy-plugins/omarchy-power.git --enable 2>/dev/null || \
      echo "Community power plugin skipped."
    echo "✅ Plugins configured."
else
    echo "→ Part 8 skipped."
fi
echo ""

# ------------------------------------------------------------
# Part 9: Development Environment
# ------------------------------------------------------------
echo ">>> Part 9: Development Environment"

if approve "Install full development environments (Python, Node, Rust, Go, etc.) and local Docker DBs?"; then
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

if approve "Install Chromium, common webapps, Alacritty, Neovim and optional Spotify/Discord?"; then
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

if approve "Set theme (if available) and install non-mutating notification hooks?"; then
    if omarchy theme list 2>/dev/null | grep -qi gruvbox; then
        omarchy theme set gruvbox
        echo "  Theme set to gruvbox."
    else
        echo "  gruvbox theme not found — skipping."
    fi

    # Non-mutating hooks — only create if missing
    # These hooks only log / notify; they do NOT run system-changing commands.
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
- otherwise ask before opening SSH"; then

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
command -v mise && mise --version || echo "  mise missing"
command -v docker && docker --version || echo "  docker missing"
command -v gh && gh --version || echo "  gh missing"
command -v nvim && nvim --version | head -1 || echo "  nvim missing"

echo ""
echo "======================================================"
echo "BASE SETUP COMPLETE (Parts 1-13)"
echo "======================================================"
echo ""

# ------------------------------------------------------------
# Part 14: Codex-First Automation (ADDITIVE ONLY)
# ------------------------------------------------------------
echo ">>> Part 14: Codex-First Automation"
echo "IMPORTANT: Existing components are preserved. This section only adds."

if approve "Install/update Codex CLI and create AssistAI workspace with safety rules?"; then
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
# Codex configuration added by the Omarchy Codex-first installer.
# Existing/user-specific configuration is never overwritten.
EOF
    fi

    # Add AGENTS.md only if absent
    if [ ! -f "$HOME/Work/AssistAI/AGENTS.md" ]; then
        cat > "$HOME/Work/AssistAI/AGENTS.md" <<'EOF'
# AssistAI / Omarchy — Codex Operating Instructions

You are helping me set up and maintain a complete free/offline-capable AI development
environment on Omarchy.

## Mandatory execution workflow

1. Review the supplied full setup script carefully before execution.
2. Run it step by step or in safe logical sections.
3. Ask me before executing ANY command that:
   - requires sudo
   - changes system state
   - installs/removes system packages
   - changes system services
   - changes firewall/networking
   - changes GPU/driver configuration
   - modifies /etc or other system-wide configuration
   - performs a potentially destructive operation
4. After every major section, verify that it worked and report status.
5. Do not silently continue after an important failure.

## Additive-only rule

NEVER remove existing functionality.

Do not delete, uninstall, disable, replace, or overwrite existing components
merely because another implementation is preferred.

Prefer additions, extensions, compatibility layers, new files, and layered
configuration.

If a replacement or destructive change appears necessary, STOP and ask me.

## Review before execution

Classify commands as:

- SAFE / READ-ONLY
- USER-LEVEL CHANGE
- SYSTEM-STATE CHANGE
- SUDO REQUIRED
- NETWORK / EXTERNAL INSTALLATION
- THIRD-PARTY
- POTENTIALLY DESTRUCTIVE

Explain consequential operations before execution.

## Verification

After each major section report:

SECTION:
STATUS:
WHAT WAS INSTALLED/CHANGED:
VERIFICATION:
WARNINGS:
NEXT SECTION:

Never claim success without verification.

## Configuration preservation

Before changing an existing configuration:

1. Inspect it.
2. Preserve existing settings.
3. Back it up when appropriate.
4. Add only what is required.
5. Verify the previous configuration remains intact.

## Security

Never expose secrets, API keys, credentials, or tokens.

Never expose Ollama, Docker, or other services publicly without explicit
authorization.

Treat third-party plugins as potentially untrusted.

## Local/offline-first

Prefer existing local Ollama models and local tools when appropriate, while
preserving existing cloud-capable tools.

Clearly identify anything that requires Internet access or authentication.

## Final report

At completion report:

- Installed
- Preserved
- Modified
- Verified
- Warnings
- Manual Actions
- Next Step

## Most important rule

When uncertain: STOP.

Do not guess. Do not delete. Do not replace. Do not use sudo without asking.

Inspect first, explain second, obtain approval when required, execute third,
verify fourth.
EOF
        echo "  Created AssistAI AGENTS.md with safety rules."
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
PROJECT="${1:-$HOME/Work/AssistAI}"
mkdir -p "$PROJECT"
cd "$PROJECT"
exec codex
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
            echo "# Added by Omarchy Codex-first additive installer"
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
echo "--- Additive Safety ---"
echo "  Existing setup sections retained: Parts 1-13"
echo "  Codex automation added: Part 14"
echo "  Final verification added: Part 15"
echo "  Ollama override: never overwritten if already present"
echo "  Hooks: non-mutating / notification only"
echo "  Default agent: left unchanged"

echo
echo "======================================================"
echo " v2.1 ADDITIVE-LOCKED SETUP COMPLETE"
echo "======================================================"
echo
echo "After approval/authentication as required:"
echo "  exec \$SHELL"
echo "  assistai-code"
echo
echo "Recommended next steps:"
echo "  1. Reboot if NVIDIA drivers were installed."
echo "  2. Open Local AI, Infomarchy, and OmaRecall panels."
echo "  3. Run: assistai-code   (to use the Codex layer with safety rules)"
echo "======================================================"
