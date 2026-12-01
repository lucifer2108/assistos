"""ASSIST OS — Sprint A · Governance API Router (Role-Hardened)"""
from typing import Any
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from src.auth.dependencies import require_authenticated_user, require_admin_user
from src.governance.guard import (
    guard, get_policies, add_policy, disable_policy,
    grant_permission, revoke_permission,
    ActionType, RiskLevel, Policy,
)

router = APIRouter(prefix="/governance", tags=["Governance — Sprint A·A3"])


class CheckRequest(BaseModel):
    action: str
    agent_id: str
    agent_role: str = "operator"
    payload: dict = {}


class PolicyRequest(BaseModel):
    policy_id: str
    name: str
    description: str
    blocked_actions: list[str] = []
    blocked_domains: list[str] = []
    max_risk_level: str = "high"


class PermissionRequest(BaseModel):
    agent_id: str
    action: str
    grant: bool = True


@router.post("/check")
async def check_action(
    req: CheckRequest,
    claims: dict[str, Any] = Depends(require_authenticated_user),
):
    """
    Run governance check for any proposed agent action.
    Non-admin callers cannot self-assert `admin` or `system` roles; their effective
    role is bound to their server-verified JWT `role` claim.
    """
    try:
        action = ActionType(req.action)
    except ValueError:
        raise HTTPException(status_code=400, detail=f"Unknown action: {req.action}")

    caller_role = claims.get("role", "operator")
    effective_role = req.agent_role if caller_role == "admin" else caller_role

    decision = await guard.check(action, req.agent_id, effective_role, req.payload)
    return {
        "allowed": decision.allowed,
        "action": decision.action,
        "effective_role": effective_role,
        "risk_level": decision.risk_level,
        "reason": decision.reason,
        "requires_human_approval": decision.requires_human_approval,
        "decision_id": decision.decision_id,
    }


@router.get("/policies")
async def list_policies(_claims: dict[str, Any] = Depends(require_authenticated_user)):
    return {"policies": [
        {"policy_id": p.policy_id, "name": p.name, "description": p.description,
         "enabled": p.enabled, "max_risk_level": p.max_risk_level}
        for p in get_policies()
    ]}


@router.post("/policies")
async def create_policy(
    req: PolicyRequest,
    _admin: dict[str, Any] = Depends(require_admin_user),
):
    p = Policy(
        policy_id=req.policy_id,
        name=req.name,
        description=req.description,
        blocked_actions=set(req.blocked_actions),
        blocked_domains=set(req.blocked_domains),
        max_risk_level=RiskLevel(req.max_risk_level),
    )
    add_policy(p)
    return {"created": True, "policy_id": req.policy_id}


@router.delete("/policies/{policy_id}")
async def delete_policy(
    policy_id: str,
    _admin: dict[str, Any] = Depends(require_admin_user),
):
    disable_policy(policy_id)
    return {"disabled": True, "policy_id": policy_id}


@router.post("/permissions")
async def manage_permission(
    req: PermissionRequest,
    _admin: dict[str, Any] = Depends(require_admin_user),
):
    try:
        action = ActionType(req.action)
    except ValueError:
        raise HTTPException(status_code=400, detail=f"Unknown action: {req.action}")
    if req.grant:
        grant_permission(req.agent_id, action)
    else:
        revoke_permission(req.agent_id, action)
    return {"agent_id": req.agent_id, "action": req.action, "granted": req.grant}


@router.get("/violations")
async def get_violations(
    agent_id: str | None = None,
    limit: int = 100,
    _claims: dict[str, Any] = Depends(require_authenticated_user),
):
    return {"violations": guard.get_violations(agent_id, limit)}


@router.get("/actions")
async def list_actions(_claims: dict[str, Any] = Depends(require_authenticated_user)):
    return {"actions": [str(a) for a in ActionType]}
