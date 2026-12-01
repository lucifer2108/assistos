# setup-ai-dev.sh — Migration Placeholder

The original conversation explicitly referenced a fully re-patched
`setup-ai-dev.sh` provisioning script for Ubuntu 22.04/24.04 and Debian 12.

The retained context identifies these fixes/concerns:

- 12 persistent issues had been addressed.
- 3 critical regressions had been restored/fixed.
- `START_TS` required patching.
- A systemd `Restart=` issue required patching.
- A systemd `Environment=` heredoc generation issue had been corrected via
  generation-time expansion.
- The intended execution command was:

  `sudo bash setup-ai-dev.sh`

## Important

The complete script body is NOT present in the currently available project
context. This file is deliberately a migration placeholder rather than a
fabricated copy. Import the authoritative script from the original machine/chat
before executing deployment.
