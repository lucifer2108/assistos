#!/bin/bash
# ============================================================
# Omarchy Single-Machine Free & Offline AI Setup
# Fully polished final version — September 2026
# Includes best complementary panels for manageability
# ============================================================
#
# This script consolidates every component from the research:
# - Ollama with secure 16k context
# - Free coding agents (OpenCode, Aider, Claude, Codex, etc.)
# - Continue.dev + VS Code
# - Voxtype dictation
# - Local AI bar widget (model lifecycle)
# - Infomarchy (live system overview)
# - OmaRecall (session memory)
# - Optional cOMApilot chat overlay
# - Full development environments
# - Docker databases, apps, themes, hooks, security
#
# Run: chmod +x omarchy-ai-setup-final.sh && ./omarchy-ai-setup-final.sh
# ============================================================

set -euo pipefail

echo "======================================================"
echo "Omarchy Single-Machine Free & Offline AI Setup"
echo "======================================================"
echo ""
echo "PRE-REQUISITES"
echo "1. Secure Boot and TPM must be disabled in BIOS."
echo "2. Running on a working Omarchy installation."
echo "3. Third-party plugins are unsandboxed — review the diff before enabling."
echo "======================================================"
echo ""

# ------------------------------------------------------------
# Part 1: System Foundation & Drivers
# ------------------------------------------------------------
echo ">>> Part 1: System Foundation & Drivers"

omarchy update

echo "Checking for NVIDIA GPU..."
if lspci | grep -qi nvidia; then
    echo "NVIDIA GPU detected."
    echo "NOTE: Community commonly uses nvidia-580xx-dkms."
    echo "      For Turing/Ampere/Ada/Blackwell you may prefer nvidia-open-dkms."
    echo "      Verify your GPU generation before proceeding."
    sudo pacman -S --needed nvidia-580xx-dkms nvidia-580xx-utils nvidia-settings || true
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

# Secure + high-context configuration
sudo mkdir -p /etc/systemd/system/ollama.service.d
sudo tee /etc/systemd/system/ollama.service.d/override.conf > /dev/null << 'EOF'
[Service]
Environment="OLLAMA_HOST=127.0.0.1:11434"
Environment="OLLAMA_CONTEXT_LENGTH=16384"
Environment="OLLAMA_NUM_PARALLEL=1"
Environment="OLLAMA_FLASH_ATTENTION=1"
EOF

sudo systemctl daemon-reload
sudo systemctl enable --now ollama
sudo systemctl restart ollama

echo "Pulling free coding models by RAM tier..."
ollama pull qwen2.5-coder:1.5b
ollama pull qwen2.5-coder:7b
ollama pull qwen2.5-coder:14b
ollama pull nomic-embed-text

echo "✅ Ollama ready on 127.0.0.1:11434 with 16k context."
echo ""

# ------------------------------------------------------------
# Part 3: Free Coding Agents
# ------------------------------------------------------------
echo ">>> Part 3: Free Coding Agents"

for agent in claude codex opencode agy copilot crush grok pi omp ori hermes; do
    echo "  → Initializing $agent..."
    $agent --version 2>/dev/null || true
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

# 2. Infomarchy — live overview of agents, Ollama, usage, machine stats
echo "  → Installing Infomarchy (system overview dashboard)..."
sudo pacman -S --needed bun 2>/dev/null || true
omarchy plugin add https://github.com/nixfred/infomarchy.git --enable 2>/dev/null || \
  echo "    Infomarchy skipped (optional but highly recommended)."

# 3. OmaRecall — inspectable session memory
echo "  → Installing OmaRecall (agent memory)..."
omarchy plugin add https://github.com/wisangdg/omarecall.git --enable 2>/dev/null || \
  echo "    OmaRecall skipped (optional but highly recommended)."

# Optional quick-chat overlay
echo "  → Installing cOMApilot (quick local chat overlay)..."
omarchy plugin add https://github.com/Deunnis/cOMApilot.git --enable 2>/dev/null || \
  echo "    cOMApilot skipped (optional)."

echo "✅ Core control panels installed."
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
  echo "Wayfinder skipped."
omarchy plugin add https://github.com/omarchy-plugins/omarchy-power.git --enable 2>/dev/null || \
  echo "Community power plugin skipped."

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

docker run -d --name pg-dev -e POSTGRES_PASSWORD=dev -p 127.0.0.1:5432:5432 postgres:16 2>/dev/null || true
docker run -d --name redis-dev -p 127.0.0.1:6379:6379 redis:7 2>/dev/null || true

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

omarchy theme set gruvbox 2>/dev/null || true

mkdir -p ~/.config/omarchy/hooks/post-update
cat > ~/.config/omarchy/hooks/post-update/01-rebuild-ai.sh << 'HOOKEOF'
#!/bin/bash
echo "[$(date)] Post-update: refreshing AI tools..." >> ~/.local/share/omarchy-hooks.log
omarchy update --ai-tools >> ~/.local/share/omarchy-hooks.log 2>&1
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
sudo ufw default deny incoming
sudo ufw default allow outgoing
sudo ufw allow ssh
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
echo "--- Context Window ---"
systemctl show ollama 2>/dev/null | grep OLLAMA_CONTEXT_LENGTH || \
  echo "  WARNING: OLLAMA_CONTEXT_LENGTH not set"

echo ""
echo "--- Coding Agents ---"
for cmd in opencode aider gemini miii claude codex; do
    command -v $cmd &>/dev/null && echo "  ✅ $cmd" || echo "  ⚠️  $cmd missing"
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
echo "SETUP COMPLETE"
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
echo "  • OLLAMA_CONTEXT_LENGTH=16384 is already set via systemd."
echo "  • Third-party plugins are unsandboxed — review source before enabling."
echo "  • Reboot once after NVIDIA driver install if you installed them."
echo "======================================================"
