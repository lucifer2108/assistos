# ASSIST OS — Foundation + OpenAI-Compatible Server

This is the canonical AssistAI foundation, extended with a real model backend
and an OpenAI-compatible HTTP API so it can be dropped straight into
**Open WebUI** as a custom model provider.

```
cmd request  ->  assistai CLI / API server
                     -> Runtime (kernel)
                         -> AgentLoop  (memory + system prompt)
                             -> ModelRouter
                                 -> Ollama (local, default)
                                 -> optional OpenAI-compatible fallback (Groq/OpenRouter/etc.)
```

Nothing above the ModelRouter ever talks to a model backend directly — the
router is the only subordinate connection point, so swapping models or
providers is a config change in `config/.env`, not a code change.

## What's included

- `assistai run "task"` — one-shot CLI, still works exactly like before.
- `assistai serve` — starts a FastAPI server exposing `/v1/chat/completions`
  and `/v1/models`, matching the OpenAI API shape Open WebUI expects.
- File-backed memory (`data/memory.json`) that keeps per-session
  conversation history, so context persists across requests.
- A tool registry stub, ready for you to register real tools.
- Automatic fallback: if the primary backend (Ollama) is unreachable and a
  fallback OpenAI-compatible endpoint is configured, it's used instead;
  otherwise the API returns a clear `502` explaining what's wrong (e.g.
  "Is Ollama running?") instead of crashing.

## 1. Install prerequisites (Windows)

1. **Python 3.10+** — https://www.python.org/downloads/ (check "Add to PATH"
   during install).
2. **Ollama** — https://ollama.com/download (this is the local model runner
   ASSIST OS talks to by default). After installing, pull a model:
   ```
   ollama pull qwen2.5:7b
   ```
   Ollama runs its own server on `http://localhost:11434` automatically.
3. **Open WebUI** — already installed, per your setup.

## 2. Set up ASSIST OS (cmd)

Unzip this project, then from a `cmd` prompt inside the folder:

```
setup.bat
```

This creates a virtual environment, installs dependencies, and creates
`config\.env` from the example (edit that file to change the port, the
default model, or the API key).

## 3. Start the server (cmd)

```
start.bat
```

You should see:

```
Starting ASSIST OS on http://localhost:8800 ...
INFO:     Uvicorn running on http://0.0.0.0:8800
```

Leave this window open — it's your running ASSIST OS kernel + API.

Quick check in a second cmd window:

```
curl http://localhost:8800/health
```

## 4. Connect Open WebUI

In Open WebUI: **Settings → Connections → OpenAI API → Add connection**

| Field    | Value                          |
|----------|---------------------------------|
| Base URL | `http://localhost:8800/v1`      |
| API Key  | value of `ASSISTAI_API_KEY` in `config\.env` (default `assistos-local-key`) |

Save, then refresh the model list in Open WebUI — you should see the model(s)
ASSIST OS reports from `/v1/models` (pulled live from Ollama). Pick one and
chat as normal; every message is routed through the ASSIST OS kernel, not
Ollama directly, so memory and future tool/governance logic apply.

> If Open WebUI runs inside Docker, `localhost` inside the container is not
> your host machine. Use `http://host.docker.internal:8800/v1` as the Base
> URL instead.

## 5. Run tests

```
.venv\Scripts\activate
python -m pytest tests\ -v
```

## Configuration reference (`config/.env`)

| Variable | Purpose | Default |
|---|---|---|
| `ASSISTAI_PORT` | API server port | `8800` |
| `ASSISTAI_API_KEY` | Key Open WebUI must send | `assistos-local-key` |
| `ASSISTAI_OLLAMA_BASE_URL` | Where Ollama is running | `http://localhost:11434` |
| `ASSISTAI_DEFAULT_MODEL` | Model tag to use | `qwen2.5:7b` |
| `ASSISTAI_FALLBACK_BASE_URL` | Optional cloud OpenAI-compatible endpoint | *(empty)* |
| `ASSISTAI_FALLBACK_API_KEY` | Key for that fallback endpoint | *(empty)* |
| `ASSISTAI_MEMORY_PATH` | Where conversation memory is stored | `data/memory.json` |

## Extending this foundation

- `src/assistai/tools/registry.py` — register real tools (`tools.register("name", fn)`)
  and have `AgentLoop` invoke them (function-calling) as your next step.
- `src/assistai/llm/router.py` — add more backends here (Groq, Gemini,
  OpenRouter, GitHub Models, Anthropic) behind the same `ModelRouter.chat()`
  interface, matching the model-router design already scoped for ASSIST OS v6.
- `src/assistai/memory/store.py` — currently a JSON file; swap in
  Postgres/Redis/Qdrant/Neo4j here later without touching callers.
- Historical Hermes/v1-v3 material you supplied is integration input, not a
  base to merge blindly — bring pieces in behind these same interfaces.
