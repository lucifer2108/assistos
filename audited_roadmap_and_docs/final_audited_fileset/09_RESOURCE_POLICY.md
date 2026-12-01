# ASSISTAI — 16 GB Resource Policy

## Always-on target
Keep the production baseline comfortably below physical RAM capacity.

## Rules
1. Small local model by default.
2. One heavy workload at a time.
3. Video generation is on-demand.
4. Browser automation is on-demand.
5. Heavy coding agents are on-demand.
6. Experimental AI-OS projects are never automatically enabled.
7. Measure before promoting a service to always-on.
8. Keep Docker services restartable and isolated.
9. Back up persistent volumes before major changes.
10. Do not expose administrative ports directly to the public internet.

## Promotion gate
A service becomes always-on only when:
- RAM is measured under realistic workload,
- CPU/GPU load is acceptable,
- restart/backup behavior is understood,
- authentication is configured,
- the capability is actually used.
