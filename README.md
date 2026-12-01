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

Build the frontend before first use:

```powershell
cd "assist_os\frontend"
& "C:\Program Files\nodejs\npm.cmd" install
& "C:\Program Files\nodejs\npm.cmd" run build
```

## CachyOS / Linux

```bash
cd assist_os/backend
chmod +x start_local.sh
./start_local.sh
```

Build the frontend before first use:

```bash
cd assist_os/frontend
npm install
npm run build
```

## URLs

- Workstation: http://127.0.0.1:3000
- Backend: http://127.0.0.1:8000
- Swagger: http://127.0.0.1:8000/docs
- Health: http://127.0.0.1:8000/health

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
