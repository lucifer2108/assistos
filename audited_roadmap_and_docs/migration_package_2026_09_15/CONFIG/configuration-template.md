# ASSISTAI Configuration Template

This is intentionally a template. Real credentials and infrastructure values
must be supplied from the authoritative deployment environment.

```yaml
project:
  name: ASSISTAI
  environment: development

logging:
  level: INFO
  structured: true

agent:
  enabled: false
  max_steps: 10

memory:
  enabled: false
  backend: local

tools:
  enabled: false

mesh:
  enabled: false
  nodes: []

remote_control:
  enabled: false
  require_authentication: true
  require_authorization: true
  audit: true

gui:
  enabled: false
```

Do not place passwords, API keys, private keys, or tokens in this repository.
