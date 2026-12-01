# Phase 0 — Foundation

This phase is the only always-on baseline.

Target:
- local AI
- web interface
- workflow automation
- secrets
- monitoring
- minimal backend services

Do not add revenue/video/browser workloads until the foundation is stable.

Install order:
1. host prerequisites
2. Docker
3. Ollama
4. Open WebUI
5. n8n
6. supporting database/Redis only where required
7. Vaultwarden
8. Uptime Kuma
9. health/resource checks

Recommended default model: a small 3B-class model for baseline operation.
