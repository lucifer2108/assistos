# ASSIST OS v4.0 — Complete Setup Guide

## Overview

ASSIST OS v4.0 implements the full 11-Stream Autonomous AI Operating System architecture.

```
Stream A — AI Kernel         (scheduler, event bus, task manager)
Stream B — Agent System      (Planner, Coder, Executor, Devika, OpenHands)
Stream C — Memory OS         (ChromaDB vectors, PostgreSQL, graph stubs)
Stream D — Multi-Model Fabric (Ollama, Groq, Gemini, GitHub Models, OpenRouter)
Stream E — GitHub Dev        (autonomous PR/issue/review)
Stream F — Voice OS          (AssemblyAI STT → LLM → ElevenLabs TTS)
Stream G — Device Control    (browser automation, terminal, desktop)
Stream H — Workflow Engine   (LangGraph supervisor, visual builder)
Stream I — Security Kernel   (RBAC, sandbox, audit log, vault)
Stream J — UX Layer          (dashboard, chat, memory, voice, admin)
Stream K — Distributed Net   (multi-node, GPU sharing — stubs)
```

---

## Prerequisites

| Tool | Version | Purpose |
|------|---------|---------|
| Python | 3.12+ | Backend runtime |
| PostgreSQL | 15+ | User data, tasks, audit logs |
| Redis | 7+ | Celery broker, caching |
| Node.js | 18+ | Optional: MCP client, Cline SDK |
| Docker | 24+ | Sandbox execution |
| Ollama | latest | Local LLM inference |

---

## Step 1 — Clone / Extract

```bash
unzip ASSIST_OS_v4_0_0.zip
cd assist_os_v4_0_0
```

---

## Step 2 — Python Environment

```bash
cd backend
python -m venv .venv
source .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

---

## Step 3 — Database Setup

```bash
# Start PostgreSQL and Redis
sudo systemctl start postgresql redis

# Create the database
psql -U postgres -c "CREATE DATABASE assist_os;"

# Run migrations
alembic upgrade head
```

---

## Step 4 — Environment Configuration

```bash
cp .env.example .env
nano .env    # Fill in your keys
```

### Minimum viable .env (local-only mode):

```env
DATABASE_URL=postgresql+asyncpg://postgres:postgres@localhost:5432/assist_os
AUTH_JWT_SECRET=your-secret-here-min-32-chars
OLLAMA_HOST=http://localhost:11434
OLLAMA_MODEL=mistral
CHROMA_PATH=./chroma_data
```

### To unlock each stream, add its keys:

| Stream | Required Keys | Where to Get |
|--------|--------------|--------------|
| D — Fast LLM | `GROQ_API_KEY` | https://console.groq.com |
| D — Large Context | `GEMINI_API_KEY` | https://aistudio.google.com |
| D — GPT-4o Free | `GITHUB_TOKEN` | https://github.com/settings/tokens |
| F — STT | `ASSEMBLYAI_API_KEY` | https://assemblyai.com/dashboard/signup |
| F — TTS | `ELEVENLABS_API_KEY` | https://elevenlabs.io |
| E — GitHub | `GITHUB_ACCESS_TOKEN` | https://github.com/settings/tokens |
| Gateway — Search | `SERPAPI_KEY` | https://serpapi.com |
| Gateway — Crypto | `COINGECKO_DEMO_KEY` | https://coingecko.com/en/api |

---

## Step 5 — Install Ollama and Pull Models

```bash
# Install Ollama
curl -fsSL https://ollama.ai/install.sh | sh

# Pull required models
ollama pull mistral              # Default LLM
ollama pull nomic-embed-text     # Embeddings (required for memory)
ollama pull llama3               # Optional: stronger reasoning
ollama pull codellama            # Optional: code generation
```

---

## Step 6 — Start Backend

```bash
cd backend
uvicorn src.main:app --reload --host 0.0.0.0 --port 8000
```

Expected output:
```
✅ ASSIST OS v4.0.0 — 11-Stream architecture online.
   Streams: Kernel · Agents · Memory · Models · GitHub · Voice · Security · MCP
INFO:     Uvicorn running on http://0.0.0.0:8000
```

---

## Step 7 — Open Frontend

```bash
# Double-click frontend/index.html
# OR serve it locally:
cd frontend
python -m http.server 5500
# Then open: http://localhost:5500
```

**Frontend pages:**

| Page | URL | Purpose |
|------|-----|---------|
| Dashboard | `index.html` | Live SSE telemetry, agent swarm status |
| Neural Link | `chat.html` | Multi-LLM chat interface |
| Memory | `memory.html` | ChromaDB RAG query and store |
| Gateway | `gateway.html` | 20+ API interactive test panel |
| Voice OS | `voice.html` | STT / TTS / full voice pipeline |
| Admin | `admin/index.html` | RBAC, key vault, audit logs |

---

## Step 8 — Verify All Streams

```bash
# Health check
curl http://localhost:8000/
# Returns stream map with all endpoint URLs

# Stream A — Kernel
curl http://localhost:8000/kernel/status

# Stream D — Model status
curl http://localhost:8000/models/status

# Stream F — Voice status
curl http://localhost:8000/voice/status

# Stream C — Memory
curl http://localhost:8000/memory/collections

# MCP Server (for Cline IDE)
curl http://localhost:8000/mcp/status

# Security audit log
curl http://localhost:8000/security/audit/logs

# 20+ API Gateway
curl http://localhost:8000/gateway/status

# Telemetry snapshot
curl http://localhost:8000/telemetry/snapshot
```

---

## Step 9 — Connect Cline IDE (MCP Bridge)

1. Install Cline in VS Code: Extensions → search "Cline"
2. Open Cline settings → MCP Servers
3. Add entry:

```json
{
  "assist-os": {
    "url": "http://localhost:8000/mcp",
    "tools": ["memory_search", "memory_store", "agent_chat", "create_task"]
  }
}
```

Cline can now query ChromaDB, trigger agents, and store knowledge directly from your IDE.

---

## Step 10 — Optional: Stream B External Agents

### Devika (AI Software Engineer)
```bash
git clone https://github.com/stitionai/devika
cd devika && pip install -r requirements.txt
python devika.py
# Add to .env: DEVIKA_URL=http://localhost:1337
```

### OpenHands (Composable Agents)
```bash
docker pull ghcr.io/all-hands-ai/openhands:latest
docker run -it --rm -p 3000:3000 ghcr.io/all-hands-ai/openhands:latest
# Add to .env: OPENHANDS_URL=http://localhost:3000
```

---

## Step 11 — Production Deployment (Stream K)

### Oracle Cloud Free Tier (Recommended)
```bash
# 4 ARM instances, 24GB RAM — always free
# Deploy FastAPI backend + PostgreSQL + ChromaDB here
```

### Docker Compose
```bash
docker compose up -d    # docker-compose.yml included in root
```

### Environment Variables for Production
```env
ENVIRONMENT=production
# Production disables /docs and /openapi.json endpoints
```

---

## Key Architecture Decisions

| Decision | Reason |
|----------|--------|
| Header-based auth for all API keys | Query strings logged by proxies — headers are not |
| CoinGecko Pro uses `pro-api.coingecko.com` | Different domain from Demo — not just a key swap |
| Mailchimp max 10 concurrent connections | Cache static data in Redis before it becomes a bottleneck |
| Apify free tier hard-blocks at $5 | Implement circuit breakers before hitting this limit |
| AssemblyAI rate limit at account level | All API keys under one account share concurrency pools |
| Abstract APIs use distinct keys per service | Zero-trust: compromised email key can't drain phone credits |
| Docker sandbox uses `--network=none` | Agent-generated code cannot exfiltrate data |
| Kernel routes research→Gemini | Gemini 1.5 Flash has 1M token context window |
| Kernel routes coding→Groq | Groq serves Llama 70B at ~300 tokens/sec |

---

## Upgrade from v3

```bash
# 1. Extract v4 zip
unzip ASSIST_OS_v4_0_0.zip

# 2. Copy NEW modules only
cp -r assist_os_v4_0_0/backend/src/kernel        backend/src/
cp -r assist_os_v4_0_0/backend/src/voice         backend/src/
cp -r assist_os_v4_0_0/backend/src/security      backend/src/
cp -r assist_os_v4_0_0/backend/src/gateway       backend/src/
cp -r assist_os_v4_0_0/backend/src/mcp_server    backend/src/
cp -r assist_os_v4_0_0/backend/src/admin         backend/src/
cp assist_os_v4_0_0/backend/src/core/config.py   backend/src/core/
cp assist_os_v4_0_0/backend/src/main.py          backend/src/
cp assist_os_v4_0_0/backend/src/models/router.py backend/src/models/

# 3. Append new env vars (don't overwrite)
cat assist_os_v4_0_0/backend/.env.example >> backend/.env

# 4. Install new deps
pip install psutil chromadb httpx celery

# 5. Copy new frontend pages
cp assist_os_v4_0_0/frontend/voice.html   frontend/
cp -r assist_os_v4_0_0/frontend/admin/.   frontend/admin/

# 6. Restart
uvicorn src.main:app --reload --port 8000
```

---

## API Endpoint Reference

| Prefix | Stream | Description |
|--------|--------|-------------|
| `/kernel` | A | Task scheduler, model router, event bus |
| `/registry` | B | Agent provider dispatch |
| `/memory` | C | ChromaDB store/recall/collections |
| `/models` | D | Multi-LLM chat and provider status |
| `/connectors` | E/C | GitHub + Google Drive ingestion |
| `/voice` | F | STT, TTS, full voice pipeline |
| `/workflows` | H | LangGraph supervisor, browser, terminal |
| `/security` | I | RBAC, audit log, vault |
| `/gateway` | - | 20+ third-party API proxy |
| `/admin` | J | System overview, key vault status |
| `/mcp` | A | Cline IDE bridge |
| `/telemetry/stream` | A | SSE hardware metrics |
| `/auth` | - | JWT login/register |
