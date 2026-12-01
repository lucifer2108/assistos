"""
ASSIST OS — Sprint A · Governance Layer (A3)
Architecture: Agent → ExecutionGuard → BrowserOS (never Agent → BrowserOS directly)

Every action passes through governance BEFORE execution.
Governance checks: permissions → risk → policies → allow/block
"""
import time
import uuid
from dataclasses import dataclass, field
from enum import StrEnum
from typing import Any


# ════════════════════════════════════════════════════════════════════════════════
#  MODELS
# ════════════════════════════════════════════════════════════════════════════════
class RiskLevel(StrEnum):
    LOW      = "low"
    MEDIUM   = "medium"
    HIGH     = "high"
    CRITICAL = "critical"


class ActionType(StrEnum):
    BROWSER_NAVIGATE   = "browser.navigate"
    BROWSER_CLICK      = "browser.click"
    BROWSER_FORM_FILL  = "browser.form_fill"
    BROWSER_DOWNLOAD   = "browser.download"
    BROWSER_SCREENSHOT = "browser.screenshot"
    CODE_EXECUTE       = "code.execute"
    CODE_TERMINAL      = "code.terminal"
    MEMORY_WRITE       = "memory.write"
    MEMORY_DELETE      = "memory.delete"
    API_CALL_EXTERNAL  = "api.external"
    FILE_WRITE         = "file.write"
    FILE_DELETE        = "file.delete"
    AGENT_SPAWN        = "agent.spawn"
    MODEL_SWITCH       = "model.switch"
    VAULT_READ         = "vault.read"
    VAULT_WRITE        = "vault.write"


@dataclass
class GovernanceDecision:
    allowed: bool
    action: str
    agent_id: str
    risk_level: RiskLevel
    reason: str
    policy_id: str | None = None
    requires_human_approval: bool = False
    decision_id: str = field(default_factory=lambda: str(uuid.uuid4()))
    timestamp: float = field(default_factory=time.time)
    metadata: dict = field(default_factory=dict)


@dataclass
class PolicyViolation:
    violation_id: str = field(default_factory=lambda: str(uuid.uuid4()))
    policy_id: str = ""
    agent_id: str = ""
    action: str = ""
    reason: str = ""
    risk_level: RiskLevel = RiskLevel.MEDIUM
    timestamp: float = field(default_factory=time.time)
    payload: dict = field(default_factory=dict)


# ════════════════════════════════════════════════════════════════════════════════
#  PERMISSIONS
# ════════════════════════════════════════════════════════════════════════════════
# Default permission matrix per agent role
ROLE_PERMISSIONS: dict[str, set[str]] = {
    "planner": {
        ActionType.MEMORY_WRITE,
        ActionType.API_CALL_EXTERNAL,
        ActionType.MODEL_SWITCH,
    },
    "researcher": {
        ActionType.BROWSER_NAVIGATE,
        ActionType.BROWSER_SCREENSHOT,
        ActionType.MEMORY_WRITE,
        ActionType.API_CALL_EXTERNAL,
    },
    "dev": {
        ActionType.CODE_EXECUTE,
        ActionType.FILE_WRITE,
        ActionType.MEMORY_WRITE,
        ActionType.API_CALL_EXTERNAL,
    },
    "reviewer": {
        ActionType.MEMORY_WRITE,
        ActionType.API_CALL_EXTERNAL,
    },
    "security": {
        ActionType.BROWSER_NAVIGATE,
        ActionType.MEMORY_WRITE,
        ActionType.API_CALL_EXTERNAL,
        ActionType.VAULT_READ,
    },
    "browser_agent": {
        ActionType.BROWSER_NAVIGATE,
        ActionType.BROWSER_CLICK,
        ActionType.BROWSER_FORM_FILL,
        ActionType.BROWSER_SCREENSHOT,
        ActionType.BROWSER_DOWNLOAD,
        ActionType.MEMORY_WRITE,
        ActionType.API_CALL_EXTERNAL,
    },
    "admin": set(ActionType),   # All permissions
    "system": set(ActionType),  # All permissions
}

# Override permissions for specific agents (agent_id → extra allowed actions)
_agent_overrides: dict[str, set[str]] = {}


def grant_permission(agent_id: str, action: ActionType):
    _agent_overrides.setdefault(agent_id, set()).add(str(action))


def revoke_permission(agent_id: str, action: ActionType):
    if agent_id in _agent_overrides:
        _agent_overrides[agent_id].discard(str(action))


def has_permission(agent_id: str, agent_role: str, action: ActionType) -> bool:
    role_perms = ROLE_PERMISSIONS.get(agent_role, set())
    override_perms = _agent_overrides.get(agent_id, set())
    return str(action) in role_perms or str(action) in override_perms


# ════════════════════════════════════════════════════════════════════════════════
#  POLICIES
# ════════════════════════════════════════════════════════════════════════════════
@dataclass
class Policy:
    policy_id: str
    name: str
    description: str
    blocked_actions: set[str] = field(default_factory=set)
    blocked_domains: set[str] = field(default_factory=set)
    blocked_patterns: list[str] = field(default_factory=list)
    max_risk_level: RiskLevel = RiskLevel.HIGH
    requires_approval_above: RiskLevel = RiskLevel.HIGH
    enabled: bool = True


# Built-in default policies
DEFAULT_POLICIES: list[Policy] = [
    Policy(
        policy_id="p_no_destructive",
        name="No Destructive Actions",
        description="Blocks file deletion and memory deletion without explicit approval",
        blocked_actions={ActionType.FILE_DELETE, ActionType.MEMORY_DELETE},
        max_risk_level=RiskLevel.CRITICAL,
    ),
    Policy(
        policy_id="p_vault_protection",
        name="Vault Protection",
        description="Vault writes require admin role",
        blocked_actions={ActionType.VAULT_WRITE},
        max_risk_level=RiskLevel.CRITICAL,
    ),
    Policy(
        policy_id="p_safe_browsing",
        name="Safe Browsing",
        description="Blocks navigation to known malicious domains",
        blocked_domains={
            "localhost", "127.0.0.1", "0.0.0.0",
            "169.254.169.254",  # AWS metadata service
        },
        max_risk_level=RiskLevel.HIGH,
    ),
    Policy(
        policy_id="p_no_agent_spawn",
        name="Controlled Agent Spawning",
        description="Agent spawning requires human approval",
        blocked_actions=set(),
        requires_approval_above=RiskLevel.MEDIUM,
        max_risk_level=RiskLevel.HIGH,
    ),
]

# Runtime policy store (start with defaults, can be modified via API)
_active_policies: dict[str, Policy] = {p.policy_id: p for p in DEFAULT_POLICIES}


def get_policies() -> list[Policy]:
    return [p for p in _active_policies.values() if p.enabled]


def add_policy(policy: Policy):
    _active_policies[policy.policy_id] = policy


def disable_policy(policy_id: str):
    if policy_id in _active_policies:
        _active_policies[policy_id].enabled = False


# ════════════════════════════════════════════════════════════════════════════════
#  RISK ENGINE
# ════════════════════════════════════════════════════════════════════════════════
ACTION_RISK: dict[str, RiskLevel] = {
    ActionType.BROWSER_SCREENSHOT: RiskLevel.LOW,
    ActionType.BROWSER_NAVIGATE:   RiskLevel.LOW,
    ActionType.BROWSER_CLICK:      RiskLevel.LOW,
    ActionType.API_CALL_EXTERNAL:  RiskLevel.LOW,
    ActionType.MEMORY_WRITE:       RiskLevel.LOW,
    ActionType.MODEL_SWITCH:       RiskLevel.LOW,
    ActionType.BROWSER_FORM_FILL:  RiskLevel.MEDIUM,
    ActionType.BROWSER_DOWNLOAD:   RiskLevel.MEDIUM,
    ActionType.CODE_EXECUTE:       RiskLevel.MEDIUM,
    ActionType.FILE_WRITE:         RiskLevel.MEDIUM,
    ActionType.VAULT_READ:         RiskLevel.MEDIUM,
    ActionType.CODE_TERMINAL:      RiskLevel.HIGH,
    ActionType.AGENT_SPAWN:        RiskLevel.HIGH,
    ActionType.VAULT_WRITE:        RiskLevel.HIGH,
    ActionType.MEMORY_DELETE:      RiskLevel.HIGH,
    ActionType.FILE_DELETE:        RiskLevel.CRITICAL,
}

_RISK_ORDER = [RiskLevel.LOW, RiskLevel.MEDIUM, RiskLevel.HIGH, RiskLevel.CRITICAL]


def evaluate_risk(
    action: ActionType,
    payload: dict,
    agent_id: str = "",
    context: dict | None = None,
) -> RiskLevel:
    base_risk = ACTION_RISK.get(str(action), RiskLevel.MEDIUM)

    # Escalate risk based on payload signals
    escalation_signals = [
        ("delete" in str(payload).lower(), RiskLevel.HIGH),
        ("password" in str(payload).lower(), RiskLevel.HIGH),
        ("token" in str(payload).lower(), RiskLevel.HIGH),
        ("rm -rf" in str(payload).lower(), RiskLevel.CRITICAL),
        ("drop table" in str(payload).lower(), RiskLevel.CRITICAL),
        ("format" in str(payload).lower(), RiskLevel.CRITICAL),
    ]
    # take the highest applicable level (previously the first match won, so "delete ... rm -rf" stayed HIGH)
    for condition, escalated in escalation_signals:
        if condition and _RISK_ORDER.index(escalated) > _RISK_ORDER.index(base_risk):
            base_risk = escalated

    return base_risk


def _url_blocked(url: str, blocked_domains: set[str]) -> str | None:
    """Return the reason a URL is blocked, else None. Compares the parsed hostname (not a substring of
    the URL), blocks private/loopback/link-local/reserved IPs incl. odd spellings (127.1, 2130706433,
    [::1]) and any hostname that resolves to one."""
    import ipaddress
    import socket
    from urllib.parse import urlparse
    host = (urlparse(url if "://" in url else "//" + url).hostname or "").lower().rstrip(".")
    if not host:
        return "unparseable URL"
    for d in blocked_domains:
        d = d.lower()
        if host == d or host.endswith("." + d):
            return f"domain {d}"
    candidates = []
    try:
        candidates.append(ipaddress.ip_address(host))
    except ValueError:
        try:
            candidates.append(ipaddress.ip_address(socket.inet_aton(host)))  # 127.1, decimal/hex forms
        except OSError:
            try:
                candidates += [ipaddress.ip_address(i[4][0]) for i in socket.getaddrinfo(host, None)]
            except OSError:
                pass
    for ip in candidates:
        if ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_reserved or ip.is_multicast or ip.is_unspecified:
            return f"non-public address {ip}"
    return None


# ════════════════════════════════════════════════════════════════════════════════
#  EXECUTION GUARD — the single enforcement gate
# ════════════════════════════════════════════════════════════════════════════════
_violations: list[PolicyViolation] = []


class ExecutionGuard:
    """
    The governance enforcement gate.
    Every agent action MUST pass through this before execution.

    Flow: check_permission → evaluate_risk → check_policies → allow/block
    """

    async def check(
        self,
        action: ActionType,
        agent_id: str,
        agent_role: str = "system",
        payload: dict | None = None,
        context: dict | None = None,
    ) -> GovernanceDecision:
        """
        Main entry point. Returns GovernanceDecision with allowed=True/False.
        Publishes governance events regardless of outcome.
        """
        payload = payload or {}
        context = context or {}

        # Step 1: Permission check
        if not has_permission(agent_id, agent_role, action):
            return await self._deny(
                action, agent_id, payload,
                reason=f"Role '{agent_role}' lacks permission for {action}",
                policy_id="p_rbac",
                risk=RiskLevel.MEDIUM,
            )

        # Step 2: Risk evaluation
        risk = evaluate_risk(action, payload, agent_id, context)

        # Step 3: Policy checks
        for policy in get_policies():
            # Blocked action
            if str(action) in policy.blocked_actions:
                return await self._deny(
                    action, agent_id, payload,
                    reason=f"Policy '{policy.name}' blocks this action",
                    policy_id=policy.policy_id,
                    risk=risk,
                )

            # Blocked domain (for browser actions)
            if action == ActionType.BROWSER_NAVIGATE:
                url = payload.get("url", "")
                if policy.blocked_domains:
                    why = _url_blocked(url, policy.blocked_domains)
                    if why:
                        return await self._deny(
                            action, agent_id, payload,
                            reason=f"Policy '{policy.name}' blocks navigation: {why}",
                            policy_id=policy.policy_id,
                            risk=RiskLevel.HIGH,
                        )

        # Step 4: Approval gate for high-risk actions
        requires_approval = (
            risk in (RiskLevel.HIGH, RiskLevel.CRITICAL)
        )

        # All clear
        decision = GovernanceDecision(
            allowed=True,
            action=str(action),
            agent_id=agent_id,
            risk_level=risk,
            reason="All governance checks passed",
            requires_human_approval=requires_approval,
            metadata={"payload_keys": list(payload.keys())},
        )
        await self._emit_allowed(decision)
        return decision

    async def _deny(
        self,
        action: ActionType,
        agent_id: str,
        payload: dict,
        reason: str,
        policy_id: str,
        risk: RiskLevel,
    ) -> GovernanceDecision:
        violation = PolicyViolation(
            policy_id=policy_id,
            agent_id=agent_id,
            action=str(action),
            reason=reason,
            risk_level=risk,
            payload={k: "***" for k in payload},  # Mask payload values
        )
        _violations.append(violation)

        decision = GovernanceDecision(
            allowed=False,
            action=str(action),
            agent_id=agent_id,
            risk_level=risk,
            reason=reason,
            policy_id=policy_id,
        )
        await self._emit_denied(decision, violation)
        return decision

    async def _emit_allowed(self, decision: GovernanceDecision):
        try:
            from src.event_bus.bus import bus, EventType
            await bus.emit(
                EventType.PERMISSION_GRANTED,
                {"action": decision.action, "agent_id": decision.agent_id,
                 "risk": decision.risk_level, "decision_id": decision.decision_id},
                source="governance",
            )
        except Exception:
            pass

    async def _emit_denied(self, decision: GovernanceDecision, violation: PolicyViolation):
        try:
            from src.event_bus.bus import bus, EventType
            await bus.emit(
                EventType.POLICY_VIOLATION,
                {"action": decision.action, "agent_id": decision.agent_id,
                 "reason": decision.reason, "policy_id": decision.policy_id,
                 "violation_id": violation.violation_id},
                source="governance",
            )
        except Exception:
            pass

    def get_violations(self, agent_id: str | None = None, limit: int = 100) -> list[dict]:
        vs = _violations if not agent_id else [v for v in _violations if v.agent_id == agent_id]
        return [
            {"violation_id": v.violation_id, "policy_id": v.policy_id,
             "agent_id": v.agent_id, "action": v.action, "reason": v.reason,
             "risk_level": v.risk_level, "timestamp": v.timestamp}
            for v in vs[-limit:]
        ]


# Singleton guard — all subsystems import this
guard = ExecutionGuard()
