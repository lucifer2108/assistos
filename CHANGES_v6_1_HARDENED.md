# ASSIST OS v6.1 Hardened — Resolution of All Remaining Audit Decisions

Builds directly on `ASSIST_OS_v6_0_MASTER_debugged.zip` (`CHANGES_v6_DEBUG.md`), resolving all 7 remaining architectural/security items:

1. **Authentication & RBAC Enforced Across All Backend Routers (`assist_os/backend/src/main.py`, `auth/dependencies.py`, `governance/router.py`)**:
   - Added `role` column (`viewer`, `operator`, `developer`, `admin`, default `operator`) to `User` model, schemas, and signed JWT claims.
   - Mounted all operational routers (`agents`, `memory`, `telemetry`, `kernel`, `models`, `voice`, `gateway`, `mcp_server`, `browser`, `governance`, `knowledge`, `team_brain`, `event_bus`, `workflows`, `registry`, `connectors`, `security`) behind `Depends(require_authenticated_user)` and administrative routers (`admin`, `training`, `/workflows/terminal`, `/security/vault/*`, `/security/audit/*`, `/governance/policies`, `/governance/permissions`) behind `Depends(require_admin_user)`.
   - Bound `POST /governance/check` to the caller's verified JWT `role` claim rather than trusting `req.agent_role` from the request body.
2. **Terminal Allowlist Locked Down (`assist_os/backend/src/execution/adapters.py`)**:
   - Removed `python3`, `pip`, `git`, `curl`, `wget`, `uvicorn`, `pytest`, `alembic`, `ollama`, `top`, `unzip`, `mkdir`, `cp`, `mv`, and `cat` from `TerminalExecutor.ALLOWED_COMMANDS`.
   - Restricted allowlist strictly to read-only diagnostics (`ls`, `pwd`, `echo`, `df`, `free`, `ps`, `uptime`, `whoami`, `uname`), blocked `..` path traversal and external absolute paths in arguments, and gated `/workflows/terminal` behind `require_admin_user`.
3. **All Missing Frontend Endpoints Restored (`assist_os/backend/src/main.py`)**:
   - Mounted `/workflows/supervisor`, `/workflows/scrape`, `/workflows/terminal`, `/registry/providers`, `/registry/dispatch`, `/connectors/github/ingest`, `/connectors/gdrive/ingest`, `/connectors/text/ingest`, `/training/export`, `/training/axolotl/config`, and `/sprint-a/status`.
4. **Foundation Server Hardened (`foundation/src/assistai/config/settings.py`, `server/api.py`, `config/.env.example`)**:
   - Changed default bind host from `0.0.0.0` to `127.0.0.1` (loopback-only).
   - Replaced wildcard `allow_origins=["*"]` with explicit `cors_origins` list.
   - Added startup guard rejecting placeholder API keys in `production` mode and generating a random per-process key in development when `ASSISTAI_API_KEY` is unset.
5. **Single Canonical JWT Secret (`assist_os/backend/src/core/config.py`, `auth/config.py`)**:
   - Removed the split between `core/config.py` and `auth/config.py`; `auth_settings` now proxies `settings.AUTH_JWT_SECRET` and `settings.AUTH_JWT_ALG` directly, and staging/production environments enforce an explicit `>= 32` char `AUTH_JWT_SECRET`.
6. **Cryptographically Sealed `SecretVault` & Admin-Gated Audit Log (`assist_os/backend/src/security/engine.py`, `security/router.py`)**:
   - Replaced the plaintext dict in `SecretVault` with authenticated encryption (`PBKDF2-HMAC-SHA256` 100k iterations + 16-byte random nonce + SHA-256 CTR stream cipher + constant-time `HMAC-SHA256` verification tag `v1:<nonce>:<ct>:<tag>`).
   - Restricted `/security/audit/record` and `/security/vault/*` to authenticated admins (`require_admin_user`) and bound audit entries to the verified JWT `user_id`.
7. **Self-Operating Kernel Nginx, Alertmanager & Remediation Wiring (`assist_os/self_operating_kernel/`)**:
   - Declared `map` blocks for `$authenticated_user_email` and `$authenticated_user_name` and stripped inbound `X-Auth-Email` / `X-Auth-Name` headers in `nginx/assist.local.conf`.
   - Added `monitoring/alerts.yml` and `monitoring/alertmanager.yml` wired into `monitoring/prometheus.yml`.
   - Wired `_run_host_action` in `app/automation/graphs.py` to execute live `docker compose` remediation when `ASSIST_LIVE_REMEDIATION=true` with safe dry-run fallback in test environments.
