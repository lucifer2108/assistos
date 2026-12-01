# v6 debug pass

Run in a sandbox without PyPI, so FastAPI/SQLAlchemy/pytest could not be installed. Logic that does not need them
(foundation memory/router/loop, kernel, guard, terminal/sandbox executors) was executed; routers, auth and the DB
were reviewed statically + import-graph checked. Please run `pytest` in assist_os/backend, foundation/ and
assist_os/self_operating_kernel/ once.

## Fixed
- self_operating_kernel: contained the unpatched kernel -> replaced with the patched version (see its CHANGES.md).
- backend/auth/router.py: `/auth/token` had a parameter-with-default before one without (SyntaxError) and a doubled
  `Depends` -> the auth router could not import and was silently skipped. Also 409 on unique-race, 401 (not 404/500) on bad tokens, exp+sub required.
- backend/main.py: router import failures were swallowed with a one-line warning; now tracebacks are logged and auth is required.
- backend/core/config.py: 15 settings used by admin/gateway/voice did not exist (AttributeError -> 500); .env is now exported so the
  modules that call os.getenv() actually see it.
- backend: `agents/router.py`, `memory/memory_manager.py`, `training/finetune.py` imported names that did not exist
  (available_providers, collection_count, _collection) -> /agents and /memory never mounted.
- backend/event_bus: used abandoned `aioredis` (not in requirements) and awaited a sync call -> Redis never connected.
- backend/requirements.txt: bcrypt>=4.1 breaks passlib 1.7.4 on bcrypt 5.x (pinned <5); PyYAML missing.
- backend/tests/conftest.py: AUTH_JWT_SECRET is required but never set in tests.
- governance/guard.py: SSRF check was a substring match (bypass via 127.1, 10.x, [::1], decimal IPs); risk escalation took the first match not the max.
- execution/adapters.py: terminal "allowlist" only checked the first word and ran through a shell (`ls; anything`); now exec without shell + metachar reject.
- foundation: all clients shared one global chat history; JSON memory had lost-update races and non-atomic writes;
  stream fallback duplicated text; `llm_backend` setting was ignored; null/list message content -> 422.
