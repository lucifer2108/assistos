"""ASSIST OS — Security API Router (v6.1 Hardened — Stream I)"""
from typing import Any
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from src.auth.dependencies import require_authenticated_user, require_admin_user
from src.security.engine import audit_log, vault, get_role_permissions, SandboxLevel

router = APIRouter(prefix="/security", tags=["Security"])


@router.get("/roles/{role}/permissions")
async def role_permissions(
    role: str,
    _claims: dict[str, Any] = Depends(require_authenticated_user),
):
    perms = get_role_permissions(role)
    if not perms and role not in ["viewer", "operator", "developer", "admin"]:
        raise HTTPException(404, f"Role '{role}' not found")
    return {"role": role, "permissions": perms}


@router.get("/audit/logs")
async def get_audit_logs(
    limit: int = 50,
    _admin: dict[str, Any] = Depends(require_admin_user),
):
    return {"logs": audit_log.recent(limit), "chain_valid": audit_log.verify_chain()}


class AuditRecordRequest(BaseModel):
    action: str
    details: dict = {}


@router.post("/audit/record")
async def record_audit(
    req: AuditRecordRequest,
    admin_claims: dict[str, Any] = Depends(require_admin_user),
):
    """Restricted to authenticated admins; user_id is bound to the verified JWT subject."""
    entry = audit_log.record(req.action, str(admin_claims.get("user_id", "admin")), req.details)
    return {"id": entry.id, "hash": entry.hash}


@router.get("/vault/status")
async def vault_status(_admin: dict[str, Any] = Depends(require_admin_user)):
    return {"secrets": vault.list_masked(), "encryption": "PBKDF2-HMAC-SHA256+SHA256-CTR"}


class VaultSetRequest(BaseModel):
    key: str
    value: str


@router.post("/vault/set")
async def vault_set(
    req: VaultSetRequest,
    admin_claims: dict[str, Any] = Depends(require_admin_user),
):
    vault.set(req.key, req.value)
    audit_log.record("vault.set", str(admin_claims.get("user_id", "admin")), {"key": req.key})
    return {"status": "stored_encrypted", "key": req.key}


@router.delete("/vault/{key}")
async def vault_revoke(
    key: str,
    admin_claims: dict[str, Any] = Depends(require_admin_user),
):
    if vault.revoke(key):
        audit_log.record("vault.revoke", str(admin_claims.get("user_id", "admin")), {"key": key})
        return {"status": "revoked", "key": key}
    raise HTTPException(404, f"Key '{key}' not found in vault")


@router.get("/sandbox/levels")
async def sandbox_levels(_claims: dict[str, Any] = Depends(require_authenticated_user)):
    return {
        "levels": [
            {"name": SandboxLevel.NONE, "description": "No isolation — dev only"},
            {"name": SandboxLevel.SUBPROCESS, "description": "subprocess with timeout + resource limits"},
            {"name": SandboxLevel.DOCKER, "description": "Docker container, --network=none, ephemeral FS"},
            {"name": SandboxLevel.FIRECRACKER, "description": "MicroVM isolation — production standard"},
        ],
        "current": SandboxLevel.DOCKER,
        "note": "Set SANDBOX_LEVEL in .env to upgrade isolation",
    }
