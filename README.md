# ASSIST OS

Production-oriented FastAPI backend and React 19 workstation console.

## Prerequisites

- Windows 11: Python 3.12, Node.js 22+, or Linux: Python 3.12, Node.js 22+
- Optional: Ollama with `qwen2.5-coder:3b` and `nomic-embed-text`

## Windows 11

```powershell
winget install --id Python.Python.3.12
winget install --id OpenJS.NodeJS.LTS
cd "assist_os\backend"
.\start_local.bat
```

The launcher creates a Python 3.12 environment, builds the workstation, serves it on port 3000, and starts the API on port 8000. On first run, it installs the frontend and backend dependencies. Keep the launcher window open while using the app.

## CachyOS / Linux

```bash
cd assist_os/backend
chmod +x start_local.sh
./start_local.sh
```

The launcher creates a Python 3.12 environment, builds and serves the workstation on port 3000, and starts the API on port 8000. Keep the terminal open while using the app.

## URLs

- Workstation: http://127.0.0.1:3000
- Backend: http://127.0.0.1:8000
- Swagger: http://127.0.0.1:8000/docs
- Health: http://127.0.0.1:8000/health

On first use, select **Create account** in the workstation. Sign-in uses the account email and password. Protected AI, memory, and workflow features require an authenticated session. The RYAAG ledger snapshot is stored only in the current browser; business blueprints are saved to backend memory.

## Configuration

Copy `assist_os/backend/.env.example` to `assist_os/backend/.env` and configure credentials as needed:

- `GROQ_API_KEY`, `GROQ_MODEL`
- `GEMINI_API_KEY`, `GEMINI_MODEL`
- `OPENROUTER_API_KEY`, `OPENROUTER_MODEL`
- `OLLAMA_BASE_URL`, `OLLAMA_MODEL`, `EMBED_MODEL`
- `DATABASE_URL` (defaults to local SQLite)
- `AUTH_JWT_SECRET` and `VAULT_MASTER_KEY`

Never commit `.env`. Rotate any credential that has been shared outside a secret manager.

## Docker

```bash
docker compose -f provisioning_and_audit/docker-compose.minimal.yml up -d --build
```

The stack exposes the workstation at 3000, API at 8000, and optional Open WebUI at 3001.
