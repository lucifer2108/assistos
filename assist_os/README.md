# ASSIST OS — Sprint A

## Architecture

```
Browser OS → Governance Layer → Event Bus → [Browser Runtime | Knowledge Engine | Team Brain | Telemetry]
```

Every agent action: **Agent → ExecutionGuard → BrowserOS** (governance never bypassed)

## Quick Start

```bash
chmod +x scripts/install_sprint_a.sh && ./scripts/install_sprint_a.sh
cd backend && source venv/bin/activate
uvicorn src.main:app --reload --port 8000
```

Open: `http://localhost:8000/sprint-a/status`

## Key Design Decisions

- `reasoning_summary: str` (not `reasoning_trace: dict`) with `metadata: dict`
- Redis key pattern: `assist:browser:{session_id}` with automatic TTL expiry
- Knowledge pipeline publishes typed events at all 7 stages
- Team Brain auto-logs agent completions via event bus subscription
- All 5 new PostgreSQL tables with Alembic migration

## Sprint B (Next)

Governance Expansion · Risk Engine · Policy DSL · Execution Policies
