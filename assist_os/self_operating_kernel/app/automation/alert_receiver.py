import hmac
import hashlib
from typing import Any
from app.core.config import settings
from app.automation.rules import default_rule_engine
from app.automation.cooldown import default_cooldown
from app.automation.graphs import trigger_remediation, AUTOMATION_METRICS

def compute_hmac_signature(raw_body: bytes, secret: str | None = None) -> str:
    key = (secret or settings.PROMETHEUS_HMAC_SECRET).encode("utf-8")
    return hmac.new(key, raw_body, hashlib.sha256).hexdigest()

def verify_hmac_signature(raw_body: bytes, signature: str, secret: str | None = None) -> bool:
    expected = compute_hmac_signature(raw_body, secret=secret)
    provided = signature.removeprefix("sha256=")
    return hmac.compare_digest(expected.encode("utf-8"), provided.encode("utf-8"))

def handle_prometheus_webhook(payload: dict[str, Any], now: float | None = None) -> dict[str, Any]:
    alerts = payload.get("alerts", [])
    outcomes: list[dict[str, Any]] = []
    for alert in alerts:
        labels = alert.get("labels", {})
        if alert.get("status", "firing") != "firing":
            outcomes.append({"alert": labels, "status": "ignored", "reason": f"alert_{alert.get('status')}"})
            continue
        rule = default_rule_engine.match_alert(labels)
        if not rule:
            outcomes.append({"alert": labels, "status": "ignored", "reason": "no_matching_rule"})
            continue

        allowed, reason = default_cooldown.check_and_record(
            rule_name=rule["name"],
            cooldown_s=rule.get("cooldown_s", 300),
            max_fires_per_hour=rule.get("max_fires_per_hour", 3),
            now=now,
        )
        if not allowed:
            AUTOMATION_METRICS["escalations_total"][rule["name"]] = (
                AUTOMATION_METRICS["escalations_total"].get(rule["name"], 0) + 1
            )
            outcomes.append({
                "alert": labels,
                "rule": rule["name"],
                "status": "suppressed",
                "reason": reason,
            })
            continue

        try:
            session_state = trigger_remediation(rule, labels)
        except Exception as exc:  # one failing remediation must not drop the rest of the batch
            outcomes.append({"alert": labels, "rule": rule["name"], "graph": rule["graph"],
                             "status": "failed", "error": f"{type(exc).__name__}: {exc}"})
            continue
        outcomes.append({
            "alert": labels,
            "rule": rule["name"],
            "graph": rule["graph"],
            "session_id": session_state["session_id"],
            "status": session_state["status"],
            "human_gate": session_state.get("human_gate"),
        })
    return {"processed": len(outcomes), "outcomes": outcomes}
