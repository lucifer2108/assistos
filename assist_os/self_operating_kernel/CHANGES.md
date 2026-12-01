# Debug pass - changes
Tests could not be executed in the review sandbox (no PyPI). Non-HTTP logic was run directly; HTTP layer reviewed by reading.
See the chat summary for the full list. Key fixes: pytest.ini (import path), policy path-normalisation (prod-write bypass),
reject-then-approve gate bug, resolved alerts triggering remediation, sandbox python path, SSE first-token loss,
OpenAPI components, Docker storage perms/healthcheck, worker entrypoint, openwebui DB init, setup script copy/.env guard.
