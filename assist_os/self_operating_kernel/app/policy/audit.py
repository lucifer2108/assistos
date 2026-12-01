import time
from typing import Any

POLICY_AUDIT_LOG: list[dict[str, Any]] = []
_MAX_AUDIT_ENTRIES = 10_000

def record_policy_decision(
    tool_name: str,
    action: str,
    rule_name: str,
    session_id: str = "-",
    trace_id: str = "-",
    details: dict[str, Any] | None = None,
) -> dict[str, Any]:
    entry = {
        "timestamp": time.time(),
        "tool": tool_name,
        "action": action,
        "rule": rule_name,
        "session_id": session_id,
        "trace_id": trace_id,
        "details": details or {},
    }
    POLICY_AUDIT_LOG.append(entry)
    if len(POLICY_AUDIT_LOG) > _MAX_AUDIT_ENTRIES:
        del POLICY_AUDIT_LOG[: len(POLICY_AUDIT_LOG) - _MAX_AUDIT_ENTRIES]
    return entry
