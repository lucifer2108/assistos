# ASSIST OS — P0 baseline gate

Status: IN PROGRESS. No deployment or application-code changes authorized by this gate alone.

## Scope and evidence

- Repository baseline: rewrite/production-v7 at 56b9346b5a8deef112d2d83763d42e67b2673bc6.
- Original kernel: assist_os/self_operating_kernel.
- Unified backend: assist_os/backend.
- Workstation: assist_os/frontend.
- Previously reported Node 1 smoke test: 8 passed, 0 failed; historical only.
- Current Node 1 checkout and service health: NOT VERIFIED.
- The former nested CI workflow was not at repository root. The new baseline workflow independently tests the original kernel, unified backend and frontend build. It does not deploy anything.

## Node 1 preflight

Run these checks on the authorized Node 1 host as the normal project operator. Do not paste environment files, tokens, unredacted logs or repository remote credentials into reports.

```sh
cd /opt/assist-os || exit 1
git rev-parse HEAD
git branch --show-current
git status --short
docker compose config --quiet
docker compose ps
curl --fail --silent --show-error --max-time 10 http://127.0.0.1:8000/health
```

If this directory is not a Git checkout, identify its source and deployment revision through the operator before continuing. Do not reset, pull, merge, restart, or delete volumes to reconcile it.

Run the established smoke test on the actual deployment only after verifying that it is safe for the existing data and services:

```sh
cd /opt/assist-os && ./scripts/smoke-test.sh
```

Record test exit status, pass/fail counts, revision, timestamp, service health, and Jaeger trace evidence without secrets. Confirm a recoverable backup before deployment changes.

## Acceptance

- [ ] Node 1 revision identified and mapped to repository.
- [ ] Working tree changes inventoried and preserved.
- [ ] Compose configuration valid; required services healthy.
- [ ] Existing smoke test all PASS.
- [ ] Original kernel CI tests and deterministic eval pass.
- [ ] Unified backend tests pass.
- [ ] Workstation build passes.
- [ ] Existing deployment backup and rollback path confirmed.

## Next ordered work (not complete)

1. B03-B10: model router health checks, bounded fallback, configuration consistency and regression tests.
2. C01-C05/C08: supervisor task iteration, error handling, bounded execution and checkpoint tests.
3. C06/D05-D08/F03: application adapters and authenticated connectivity.
4. Complete remaining blueprint work according to dependencies and acceptance evidence.

Preserve original kernel endpoints, Layer 0, RYAAG, security paths and Docker network topology. Do not merge or deploy on historical pass results alone.
