import posixpath
import time
from typing import Any
import yaml
from app.policy.audit import record_policy_decision
from app.security.paths import safe_join
from app.core.config import settings

DEFAULT_POLICY_YAML = """
policies:
  - name: no-external-network-from-code-exec
    match:
      tool: code_exec
    deny_if:
      network_egress: true
    action: block

  - name: human-approval-for-prod-writes
    match:
      tool: file_write
      path_prefix: /data/prod/
    action: require_approval
    approvers: ["admin"]

  - name: human-approval-for-high-risk
    match:
      risk: high
    action: require_approval
    approvers: ["admin"]

  - name: auto-approve-low-risk-reads
    match:
      tool: [file_read, sql_query, ryaag_query, restart_service]
      risk: low
    action: allow
"""

class PolicyEngine:
    def __init__(self, policy_yaml: str = DEFAULT_POLICY_YAML) -> None:
        parsed = yaml.safe_load(policy_yaml) or {}
        self.policies: list[dict[str, Any]] = parsed.get("policies", [])
        self._standing_approvals: dict[tuple[str, str, str], float] = {}

    @staticmethod
    def normalize_path(path: str) -> str:
        """Canonical absolute form so 'data/prod/x', '/data/prod/x' and '/data/prod/../prod/x' all match alike."""
        return posixpath.normpath("/" + path.lstrip("/")) if path else ""

    def grant_standing_approval(self, session_id: str, tool_name: str, path_prefix: str = "*", ttl_s: int = 3600) -> str:
        key = (session_id, tool_name, path_prefix)
        self._standing_approvals[key] = time.time() + ttl_s
        return f"{session_id}:{tool_name}:{path_prefix}"

    def has_standing_approval(self, session_id: str, tool_name: str, path: str = "") -> bool:
        now = time.time()
        for key, expiry in list(self._standing_approvals.items()):
            if now > expiry:
                del self._standing_approvals[key]
                continue
            sess, tname, prefix = key
            if sess == session_id and tname == tool_name:
                if prefix == "*":
                    return True
                np, npre = self.normalize_path(path), self.normalize_path(prefix)
                if np == npre or np.startswith(npre.rstrip("/") + "/"):
                    return True
        return False

    def check_registration(self, tool_name: str, risk: str, network_egress: bool = False) -> None:
        for rule in self.policies:
            match = rule.get("match", {})
            deny_if = rule.get("deny_if", {})
            if match.get("tool") == tool_name and deny_if.get("network_egress") is True and network_egress:
                record_policy_decision(tool_name, "block", rule["name"], details={"stage": "registration"})
                raise PermissionError(f"Policy {rule['name']!r} blocked registration of {tool_name!r}")

    def evaluate_runtime(
        self,
        tool_name: str,
        risk: str,
        args: dict[str, Any],
        session_id: str = "-",
        trace_id: str = "-",
        explicitly_approved: bool = False,
        network_egress: bool = False,
    ) -> dict[str, Any]:
        path_arg = self.normalize_path(str(args.get("path", "")))

        for rule in self.policies:
            match = rule.get("match", {})
            deny_if = rule.get("deny_if", {})
            rule_tools = match.get("tool")
            if isinstance(rule_tools, str) and rule_tools != tool_name:
                continue
            if isinstance(rule_tools, list) and tool_name not in rule_tools:
                continue

            if "network_egress" in deny_if:
                if bool(deny_if["network_egress"]) != bool(network_egress or args.get("network_egress", False)):
                    continue

            if "path_prefix" in match:
                prefix = self.normalize_path(match["path_prefix"])
                if not (path_arg == prefix or path_arg.startswith(prefix.rstrip("/") + "/")):
                    continue

            if "risk" in match and match["risk"] != risk:
                continue

            action = rule.get("action", "allow")
            if action == "require_approval":
                if explicitly_approved or self.has_standing_approval(session_id, tool_name, path_arg):
                    if explicitly_approved:
                        prefix = match.get("path_prefix", "*")
                        self.grant_standing_approval(session_id, tool_name, prefix)
                    entry = record_policy_decision(tool_name, "allow", f"{rule['name']} (approved)", session_id, trace_id)
                    return entry
                return record_policy_decision(tool_name, "require_approval", rule["name"], session_id, trace_id)

            return record_policy_decision(tool_name, action, rule["name"], session_id, trace_id)

        return record_policy_decision(tool_name, "allow", "default-allow", session_id, trace_id)

    def check_postcondition(self, tool_name: str, args: dict[str, Any], result: Any) -> bool:
        if tool_name == "file_write" and isinstance(result, dict) and "resolved" in result:
            safe_join(settings.STORAGE_ROOT, args.get("path", ""))
        return True

default_policy_engine = PolicyEngine()
