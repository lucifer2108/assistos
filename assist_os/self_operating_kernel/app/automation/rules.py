from typing import Any
import yaml

DEFAULT_RULES_YAML = """
rules:
  - name: kernel-unhealthy
    match:
      alertname: KernelUnhealthy
      severity: critical
    graph: restart_kernel
    cooldown_s: 300
    max_fires_per_hour: 3

  - name: disk-full
    match:
      alertname: DiskSpaceLow
      severity: warning
    graph: disk_cleanup
    cooldown_s: 3600
    max_fires_per_hour: 2

  - name: dlq-backlog
    match:
      alertname: WorkerDLQNonEmpty
      severity: warning
    graph: dlq_replay
    cooldown_s: 600
    max_fires_per_hour: 4

  - name: canary-regression
    match:
      alertname: CanaryRegressionDetected
      severity: critical
    graph: rollback_deploy
    cooldown_s: 300
    max_fires_per_hour: 2
"""

class RuleEngine:
    def __init__(self, rules_yaml: str = DEFAULT_RULES_YAML) -> None:
        parsed = yaml.safe_load(rules_yaml) or {}
        self.rules: list[dict[str, Any]] = parsed.get("rules", [])

    def match_alert(self, labels: dict[str, str]) -> dict[str, Any] | None:
        for rule in self.rules:
            expected = rule.get("match", {})
            if all(labels.get(k) == v for k, v in expected.items()):
                return rule
        return None

default_rule_engine = RuleEngine()
