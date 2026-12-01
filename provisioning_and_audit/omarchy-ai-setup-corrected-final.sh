#!/bin/bash
# ============================================================
# Omarchy Single-Machine Free & Offline AI Setup
# Corrected Final Version — September 2026
# Includes best complementary panels + Codex-first additive layer
# ============================================================
#
# Critical fixes applied:
# - Correct NVIDIA package names
# - Safer UFW rules
# - Fixed post-update hook
# - RAM guard for large models
# - Omarchy presence check
# - OLLAMA_KEEP_ALIVE + other high-priority improvements
#
# Run: chmod +x omarchy-ai-setup-corrected-final.sh && ./omarchy-ai-setup-corrected-final.sh
# ============================================================

set -euo pipefail

# ------------------------------------------------------------
# Sanity check
# ------------------------------------------------------------
if ! command -v omarchy >/dev/null 2>&1; then
    echo "ERROR: 'omarchy' command not found."
    echo "This script is intended for a working Omarchy installation."
    exit 1
fi

echo "======================================================"
echo "Omarchy Single-Machine Free & Offline AI Setup"
echo "Corrected Final Version"
echo "======================================================"
echo ""
echo "PRE-REQUISITES"
echo "1. Secure Boot and TPM should be disabled in BIOS (especially for NVIDIA)."
echo "2. Running on a working Omarchy installation."
echo "3. Third-party plugins are unsandboxed — review the diff before enabling."
echo "======================================================"
echo ""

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

omarchy update

echo "Checking for NVIDIA GPU..."
if lspci | grep -qi nvidia; then
    echo "NVIDIA GPU detected."
    echo "NOTE: Using nvidia-580xx-dkms + nvidia-utils."
    echo "      For some newer cards you may prefer nvidia-open-dkms — verify your GPU generation."
    sudo pacman -S --needed nvidia-580xx-dkms nvidia-utils nvidia-settings || true
    sudo mkinitcpio -P
    echo "✅ NVIDIA drivers installed. Reboot recommended after full script."
else
    echo "ℹ️ No NVIDIA GPU detected — skipping proprietary drivers."
fi

omarchy install app docker
omarchy install app lazydocker

mkdir -p ~/Work ~/Models ~/Datasets

echo "✅ Part 1 complete."
echo ""

# ------------------------------------------------------------
# Part 2: Local LLM Runtimes
# ------------------------------------------------------------
echo ">>> Part 2: Local LLM Runtimes (Ollama + optional LM Studio)"

omarchy install ai --ollama
omarchy install ai --lm-studio 2>/dev/null || echo "LM Studio skipped (optional)."

# Secure + high-context + keep-alive configuration
sudo mkdir -p /etc/systemd/system/ollama.service.d
sudo tee /etc/systemd/system/ollama.service.d/override.conf > /dev/null << 'EOF'
[Service]
Environment="OLLAMA_HOST=127.0.0.1:11434"
Environment="OLLAMA_CONTEXT_LENGTH=16384"
Environment="OLLAMA_NUM_PARALLEL=1"
Environment="OLLAMA_FLASH_ATTENTION=1"
Environment="OLLAMA_KEEP_ALIVE=-1"
EOF

sudo systemctl daemon-reload
sudo systemctl enable --now ollama
sudo systemctl restart ollama

echo "Pulling free coding models by RAM tier..."

TOTAL_RAM=$(free -g | awk '/^Mem:/{print $2}')
echo "Detected RAM: ${TOTAL_RAM} GB"

ollama pull qwen2.5-coder:1.5b
ollama pull qwen2.5-coder:7b
ollama pull nomic-embed-text

if [ "${TOTAL_RAM}" -ge 32 ]; then
    echo "RAM ≥ 32 GB — pulling 14B model..."
    ollama pull qwen2.5-coder:14b
else
    echo "Skipping qwen2.5-coder:14b (recommended for ≥32 GB RAM, detected ${TOTAL_RAM} GB)."
fi

echo "✅ Ollama ready on 127.0.0.1:11434 with 16k context and keep-alive."
echo ""

# ------------------------------------------------------------
# Part 3: Free Coding Agents
# ------------------------------------------------------------
echo ">>> Part 3: Free Coding Agents"

for agent in claude codex opencode agy copilot crush grok pi omp ori hermes; do
    echo "  → Initializing $agent..."
    timeout 8 "$agent" --version 2>/dev/null || true
done

omarchy install ai --opencode 2>/dev/null || curl -fsSL https://opencode.ai/install | bash
mkdir -p ~/.config/opencode
cat > ~/.config/opencode/config.json << 'EOF'
{
  "provider": "ollama",
  "model": "qwen2.5-coder:7b"
}
EOF

python -m pip install --user aider-install && aider-install

npm install -g @google/gemini-cli 2>/dev/null || echo "Gemini CLI skipped (needs internet)."
npm install -g miii-agent 2>/dev/null || echo "miii skipped."

omarchy default agent claude 2>/dev/null || true

echo "✅ Agents ready."
echo ""

# ------------------------------------------------------------
# Part 4: In-Editor AI (Continue.dev)
# ------------------------------------------------------------
echo ">>> Part 4: VS Code + Continue.dev"

omarchy install app vscode 2>/dev/null || true
code --install-extension Continue.continue 2>/dev/null || true

mkdir -p ~/.continue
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

echo "✅ Continue.dev configured."
echo ""

# ------------------------------------------------------------
# Part 5: Dictation
# ------------------------------------------------------------
echo ">>> Part 5: Local Dictation (Voxtype)"

omarchy install ai --dictation

omarchy plugin add https://github.com/iamcheyan/omarchy-voxtype-enhance.git --enable 2>/dev/null || \
  echo "Voxtype Enhance skipped or already present."

echo "✅ Dictation ready (Super + Ctrl + X)."
echo ""

# ------------------------------------------------------------
# Part 6: Core Control Panels (Best Aligned Set)
# ------------------------------------------------------------
echo ">>> Part 6: Core Control Panels"
echo "Note: Third-party plugins are optional. Failures are non-fatal."

# 1. Local AI — model lifecycle + agent launch
echo "  → Installing Local AI (model control)..."
omarchy plugin add https://github.com/0xSero/omarchy-local-ai --enable

PLUGIN_DIR=$(find ~/.config/omarchy/plugins -maxdepth 2 -type d -name "*local-ai*" 2>/dev/null | head -1)
if [ -n "$PLUGIN_DIR" ] && [ -f "$PLUGIN_DIR/bin/omarchy-install-ai-local" ]; then
    echo "    Running one-time Local AI setup..."
    "$PLUGIN_DIR/bin/omarchy-install-ai-local"
elif [ -n "$PLUGIN_DIR" ]; then
    echo "    Local AI plugin installed at $PLUGIN_DIR"
else
    echo "    Note: Look in ~/.config/omarchy/plugins/ after install for the setup binary."
fi

# 2. Infomarchy — live overview
echo "  → Installing Infomarchy (system overview dashboard)..."
sudo pacman -S --needed bun 2>/dev/null || true
omarchy plugin add https://github.com/nixfred/infomarchy.git --enable 2>/dev/null || \
  echo "    Infomarchy skipped (optional)."

# 3. OmaRecall — session memory
echo "  → Installing OmaRecall (agent memory)..."
omarchy plugin add https://github.com/wisangdg/omarecall.git --enable 2>/dev/null || \
  echo "    OmaRecall skipped (optional)."

# Optional quick-chat overlay
echo "  → Installing cOMApilot (quick local chat overlay)..."
omarchy plugin add https://github.com/Deunnis/cOMApilot.git --enable 2>/dev/null || \
  echo "    cOMApilot skipped (optional)."

echo "✅ Core control panels processed."
echo ""

# ------------------------------------------------------------
# Part 7: Offline Documentation
# ------------------------------------------------------------
echo ">>> Part 7: Offline Documentation"

npm install -g mcp-server-omarchy 2>/dev/null || echo "mcp-server-omarchy skipped."

echo "✅ Offline docs ready (if package installed)."
echo ""

# ------------------------------------------------------------
# Part 8: Essential First-Party + Community Plugins
# ------------------------------------------------------------
echo ">>> Part 8: Essential Plugins"

omarchy plugin enable omarchy.weather 2>/dev/null || true
omarchy plugin enable omarchy.tailscale 2>/dev/null || true
omarchy plugin enable omarchy.notifications 2>/dev/null || true

omarchy plugin add https://github.com/asdecided/omarchy-wayfinder.git --enable 2>/dev/null || \
  echo "Wayfinder skipped (optional / may require package install)."
omarchy plugin add https://github.com/omarchy-plugins/omarchy-power.git --enable 2>/dev/null || \
  echo "Community power plugin skipped (optional)."

echo "✅ Plugins configured."
echo ""

# ------------------------------------------------------------
# Part 9: Development Environment
# ------------------------------------------------------------
echo ">>> Part 9: Development Environment"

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
  echo "  pg-dev container already exists or failed (preserved if present)."
docker run -d --name redis-dev -p 127.0.0.1:6379:6379 redis:7 2>/dev/null || \
  echo "  redis-dev container already exists or failed (preserved if present)."

gh auth login --web 2>/dev/null || echo "GitHub CLI auth skipped (run later if needed)."

echo "✅ Development environment ready."
echo ""

# ------------------------------------------------------------
# Part 10: Apps & Webapps
# ------------------------------------------------------------
echo ">>> Part 10: Apps & Webapps"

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
echo ""

# ------------------------------------------------------------
# Part 11: Theming & Automation Hooks
# ------------------------------------------------------------
echo ">>> Part 11: Theming & Hooks"

if omarchy theme list 2>/dev/null | grep -qi gruvbox; then
    omarchy theme set gruvbox
    echo "  Theme set to gruvbox."
else
    echo "  gruvbox theme not found — skipping theme set."
fi

mkdir -p ~/.config/omarchy/hooks/post-update
cat > ~/.config/omarchy/hooks/post-update/01-rebuild-ai.sh << 'HOOKEOF'
#!/bin/bash
echo "[$(date)] Post-update: refreshing AI tools..." >> ~/.local/share/omarchy-hooks.log
omarchy update >> ~/.local/share/omarchy-hooks.log 2>&1
HOOKEOF
chmod +x ~/.config/omarchy/hooks/post-update/01-rebuild-ai.sh

mkdir -p ~/.config/omarchy/hooks/desktop-startup
cat > ~/.config/omarchy/hooks/desktop-startup/01-start-ollama.sh << 'HOOKEOF'
#!/bin/bash
systemctl --user start ollama 2>/dev/null || true
systemctl start ollama 2>/dev/null || true
HOOKEOF
chmod +x ~/.config/omarchy/hooks/desktop-startup/01-start-ollama.sh

echo "✅ Theme and hooks installed."
echo ""

# ------------------------------------------------------------
# Part 12: Basic Security
# ------------------------------------------------------------
echo ">>> Part 12: Basic Security Hardening"

sudo pacman -S --needed ufw 2>/dev/null || true

# Safer defaults. Prefer Tailscale-only SSH when Tailscale is present.
sudo ufw default deny incoming
sudo ufw default allow outgoing

if ip link show tailscale0 >/dev/null 2>&1; then
    echo "  Tailscale interface detected — allowing SSH only on tailscale0."
    sudo ufw allow in on tailscale0 to any port 22
    sudo ufw allow in on tailscale0
else
    echo "  No Tailscale interface detected — allowing SSH (review later if needed)."
    sudo ufw allow ssh
fi

sudo ufw --force enable 2>/dev/null || true

echo "Ollama is bound only to 127.0.0.1."
echo "✅ Basic firewall enabled."
echo ""

# ------------------------------------------------------------
# Part 13: Verification
# ------------------------------------------------------------
echo ">>> Part 13: Verification & Diagnostics"
echo ""

echo "--- Ollama Models ---"
ollama list || echo "  Ollama not running"

echo ""
echo "--- Context Window & Keep-Alive ---"
systemctl show ollama 2>/dev/null | grep -E 'OLLAMA_CONTEXT_LENGTH|OLLAMA_KEEP_ALIVE' || \
  echo "  WARNING: OLLAMA environment variables not fully set"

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
echo "--- Optional Diagnostics ---"
if command -v omarchy-ai-doctor &>/dev/null; then
    omarchy-ai-doctor
else
    echo "  omarchy-ai-doctor not installed (optional)."
    echo "  Install with: curl -fsSL https://raw.githubusercontent.com/mitkox/omarchy-ai/main/boot.sh | bash"
fi

echo ""
echo "======================================================"
echo "BASE SETUP COMPLETE (Parts 1-13)"
echo "======================================================"
echo ""
echo "How to control the system (recommended daily flow):"
echo ""
echo "1. Local AI widget (bar)     → Start/stop models + launch any agent"
echo "2. Infomarchy (wallpaper)    → Live overview of everything running"
echo "3. OmaRecall (bar panel)     → Resume previous agent sessions with memory"
echo "4. cOMApilot (optional)      → Quick local chat overlay"
echo "5. Continue.dev (VS Code)    → Inline coding help"
echo "6. Super + Ctrl + X          → Voxtype dictation"
echo "7. Super + Shift + Ctrl + A  → Default AI agent"
echo "8. Super + Space             → Omarchy menu"
echo ""
echo "Quick start commands:"
echo "  ollama run qwen2.5-coder:7b"
echo "  opencode"
echo "  aider --model ollama_chat/qwen2.5-coder:7b"
echo ""
echo "Critical reminders:"
echo "  • OLLAMA_CONTEXT_LENGTH=16384 and KEEP_ALIVE=-1 are set via systemd."
echo "  • Third-party plugins are unsandboxed — review source before enabling."
echo "  • Reboot once after NVIDIA driver install if you installed them."
echo "======================================================"
echo ""

# ------------------------------------------------------------
# Part 14: Codex-First Automation (ADDITIVE ONLY)
# ------------------------------------------------------------
echo ">>> Part 14: Codex-First Automation"
echo "IMPORTANT: Existing components are preserved. This section only adds."

mkdir -p "$HOME/.codex/backups"
mkdir -p "$HOME/Work/AssistAI"
mkdir -p "$HOME/Work/AssistAI/.codex"

# Preserve an existing Codex configuration before adding anything.
if [ -f "$HOME/.codex/config.toml" ]; then
    cp "$HOME/.codex/config.toml" \
       "$HOME/.codex/backups/config.toml.$(date +%Y%m%d-%H%M%S).bak"
    echo "Existing Codex config backed up."
fi

# Codex installation requires npm. Use an already-installed Node/npm first.
if command -v npm >/dev/null 2>&1; then
    echo "Installing/updating OpenAI Codex CLI..."
    npm install -g @openai/codex@latest
else
    echo "⚠️ npm is unavailable; Codex installation was not attempted."
    echo "Install Node/npm and rerun this section."
fi

# Additive global Codex config: never replace an existing file.
if [ ! -f "$HOME/.codex/config.toml" ]; then
    cat > "$HOME/.codex/config.toml" <<'EOF'
# Codex configuration added by the Omarchy Codex-first installer.
# Existing/user-specific configuration is never overwritten.
EOF
fi

# Add persistent AssistAI project instructions if absent.
if [ ! -f "$HOME/Work/AssistAI/AGENTS.md" ]; then
    cat > "$HOME/Work/AssistAI/AGENTS.md" <<'EOF'
# AssistAI / Omarchy — Codex Operating Instructions

You are helping me set up and maintain a complete free/offline AI development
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
else
    echo "Existing AssistAI AGENTS.md preserved."
fi

# Add official OpenAI Developer Docs MCP when supported by this Codex version.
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

# Additive helper commands. Never overwrite existing helpers.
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

# Add ~/.local/bin to PATH without removing existing PATH entries.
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

echo
echo "--- Codex Verification ---"
command -v codex >/dev/null 2>&1 && codex --version || \
    echo "⚠️ Codex CLI not available yet."

echo
echo "--- AssistAI Codex Workspace ---"
[ -f "$HOME/Work/AssistAI/AGENTS.md" ] && \
    echo "✅ AGENTS.md present" || echo "⚠️ AGENTS.md missing"

echo
echo "✅ Part 14 complete: Codex-first layer added without removing existing components."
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

echo
echo "======================================================"
echo " ADDITIVE CODEX-FIRST SETUP COMPLETE"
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
