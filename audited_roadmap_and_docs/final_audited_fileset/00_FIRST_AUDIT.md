# ASSISTAI — First Architecture Audit
Date: 2026-09-29

## Audit basis
Primary source: `DeepSeek - Into the Unknown.PDF`, especially the final Master Project List and Updated Phased Installation Plan on pages 165–169.

The source contains:
- Tier 1: Ollama, n8n, OpenCode, omarchy-mcp-server, omarchy-voice, Kai 9000, aniope.
- Tier 2: free-tier/server and API-key automation projects.
- Tier 3: MoneyPrinterTurbo, shortsmith, Mixpost, Postmill, OpenSEO, Mautic, Gumroad, Upwork/Fiverr, MedusaJS, AffEasy.
- Tier 4: multiple experimental agent, mobile-control, AI-OS, browser, infrastructure and provisioning projects.
- A 15+ day alternating system/earning installation sequence.

## Findings

### A1 — Resource gating is missing from the source sequence
The source sequence installs several potentially heavy workloads without a single-machine resource gate.

Decision:
- 16 GB RAM is the production constraint.
- Heavy workloads become on-demand/optional profiles.
- One heavy workload at a time.
- Larger models are not part of the always-on baseline.

### A2 — Security-sensitive automation is mixed into normal setup
The source lists automatic account registration/API-key acquisition and API harvesting alongside ordinary infrastructure.

Decision:
- These are NOT part of the production baseline.
- Credential management is handled through a proper secrets layer.
- Account creation and API acquisition remain manual/explicit unless a provider officially supports automation.

### A3 — Experimental AI-OS projects are overrepresented in the installation path
The source includes OpenDAN, Trinity, Elephant Agent, nimbus-os, AgenticOS, ThorOS, OSONE, Turing AI OS, BuckyOS and several competing mobile/agent systems.

Decision:
- Preserve them in R&D.
- Do not install them on the 16 GB production machine until a specific project proves a concrete advantage.

### A4 — Too many competing tools are scheduled before validation
The source includes multiple content generators, social schedulers, browser-control stacks and agent frameworks.

Decision:
- Select one implementation per capability first.
- Keep alternatives in a replacement pool.
- Promote a replacement only after a measurable test.

### A5 — The source's first-day foundation is too narrow for the revised production architecture
The source begins with Ollama + n8n. The revised foundation adds the operational layer needed for a maintainable single-machine system:
- Open WebUI
- secrets management
- monitoring
- database/backend dependencies where required
- Docker isolation/resource limits

## Audit conclusion

The source document is retained as the strategic inventory. The production implementation is refactored into separate phase files.

The resulting architecture is:

Foundation
→ Local AI interface
→ Automation
→ Security/monitoring
→ On-demand revenue tools
→ Business layer
→ Optional autonomous agents
→ Infrastructure scaling
→ R&D

No source project is silently treated as production-ready merely because it appears in the original master list.
