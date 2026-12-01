# ASSISTAI — Phased Installation Roadmap
## Single-machine / 16 GB RAM edition

### Phase 0 — Foundation
Goal: stable, secure, usable base.

Install:
1. Docker + Compose
2. Ollama + small default model
3. Open WebUI
4. n8n
5. PostgreSQL/Redis only where required
6. Vaultwarden
7. Uptime Kuma

Gate:
- Stable boot/restart
- health checks pass
- no sustained memory pressure
- local AI usable
- n8n workflow executes

### Phase 1 — Revenue Capability
Add only after Phase 0 is stable:
- Browser Use
- one content-generation tool
- one social scheduler

Rule:
Never run browser automation + video generation + large model concurrently.

### Phase 2 — Business Layer
Add after real leads or recurring work:
- Twenty CRM
- Plausible
- simple invoicing/payment tracking

### Phase 3 — Higher Autonomy
Add as optional profiles:
- OpenClaw
- OpenCode
- OpenHands
- LangGraph/custom agents only if required

### Phase 4 — Scale
Only after sustained need:
- Coolify
- Tailscale
- Homarr
- larger models
- distributed infrastructure

### Promotion rule
A component moves from R&D/on-demand to always-on only after:
1. functional validation,
2. resource measurement,
3. security review,
4. demonstrated usefulness.
