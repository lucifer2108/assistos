"""
ASSIST OS — Security Kernel (v6.1 Hardened — Stream I)
Features:
  - RBAC with granular permission scopes
  - Authenticated cryptographic SecretVault (PBKDF2-HMAC-SHA256 + SHA256-CTR + HMAC-SHA256 tag)
  - Tamper-evident hash-chained AuditLog
"""
import hashlib
import hmac
import json
import os
import secrets
import time
import uuid
from enum import StrEnum
from typing import Any
from src.core.config import settings


class PermissionScope(StrEnum):
    READ_MEMORY = "memory:read"
    READ_LOGS = "logs:read"
    READ_AGENTS = "agents:read"
    READ_MODELS = "models:read"
    WRITE_MEMORY = "memory:write"
    WRITE_AGENTS = "agents:write"
    EXECUTE_CODE = "code:execute"
    EXECUTE_TERMINAL = "terminal:execute"
    MANAGE_WORKFLOWS = "workflows:manage"
    ADMIN_USERS = "admin:users"
    ADMIN_KEYS = "admin:keys"
    ADMIN_ALL = "admin:all"


class SandboxLevel(StrEnum):
    NONE = "none"
    SUBPROCESS = "process"
    DOCKER = "docker"
    FIRECRACKER = "vm"


ROLE_PERMISSIONS: dict[str, list[PermissionScope]] = {
    "viewer": [
        PermissionScope.READ_MEMORY,
        PermissionScope.READ_LOGS,
        PermissionScope.READ_AGENTS,
        PermissionScope.READ_MODELS,
    ],
    "operator": [
        PermissionScope.READ_MEMORY, PermissionScope.WRITE_MEMORY,
        PermissionScope.READ_AGENTS, PermissionScope.WRITE_AGENTS,
        PermissionScope.READ_MODELS, PermissionScope.READ_LOGS,
        PermissionScope.MANAGE_WORKFLOWS,
    ],
    "developer": [
        PermissionScope.READ_MEMORY, PermissionScope.WRITE_MEMORY,
        PermissionScope.READ_AGENTS, PermissionScope.WRITE_AGENTS,
        PermissionScope.READ_MODELS, PermissionScope.READ_LOGS,
        PermissionScope.MANAGE_WORKFLOWS,
        PermissionScope.EXECUTE_CODE, PermissionScope.EXECUTE_TERMINAL,
    ],
    "admin": [scope for scope in PermissionScope],
}


def check_permission(role: str, scope: PermissionScope) -> bool:
    return scope in ROLE_PERMISSIONS.get(role, [])


def get_role_permissions(role: str) -> list[str]:
    return [s.value for s in ROLE_PERMISSIONS.get(role, [])]


class AuditEntry:
    def __init__(self, action: str, user_id: str, details: dict, prev_hash: str = ""):
        self.id = str(uuid.uuid4())
        self.timestamp = time.time()
        self.action = action
        self.user_id = user_id
        self.details = details
        self.prev_hash = prev_hash
        self.hash = self._compute_hash()

    def _compute_hash(self) -> str:
        data = f"{self.timestamp}{self.action}{self.user_id}{json.dumps(self.details, sort_keys=True)}{self.prev_hash}"
        return hashlib.sha256(data.encode()).hexdigest()[:16]

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "timestamp": self.timestamp,
            "action": self.action,
            "user_id": self.user_id,
            "details": self.details,
            "prev_hash": self.prev_hash,
            "hash": self.hash,
        }


class AuditLog:
    def __init__(self):
        self._entries: list[AuditEntry] = []

    def record(self, action: str, user_id: str, details: dict | None = None) -> AuditEntry:
        prev_hash = self._entries[-1].hash if self._entries else ""
        entry = AuditEntry(action, user_id, details or {}, prev_hash)
        self._entries.append(entry)
        return entry

    def recent(self, limit: int = 50) -> list[dict]:
        return [e.to_dict() for e in reversed(self._entries[-limit:])]

    def verify_chain(self) -> bool:
        prev_hash = ""
        for entry in self._entries:
            if entry.prev_hash != prev_hash or entry.hash != entry._compute_hash():
                return False
            prev_hash = entry.hash
        return True


class SecretVault:
    """
    Authenticated encrypted secret store.
    Values are never stored in plaintext in `_store`: each entry is sealed with a
    per-secret 16-byte random salt/nonce, PBKDF2-HMAC-SHA256 (100,000 iterations)
    derived encryption + MAC keys, SHA-256 CTR stream encryption, and an
    HMAC-SHA256 authentication tag verified in constant time on decryption.
    """
    def __init__(self, master_key: str | None = None):
        self._store: dict[str, str] = {}
        raw_key = master_key or getattr(settings, "VAULT_MASTER_KEY", "") or settings.AUTH_JWT_SECRET
        self._master_key = raw_key.encode("utf-8")

    def _derive_keys(self, nonce: bytes) -> tuple[bytes, bytes]:
        dk = hashlib.pbkdf2_hmac("sha256", self._master_key, nonce, 100_000, dklen=64)
        return dk[:32], dk[32:]

    @staticmethod
    def _xor_keystream(data: bytes, enc_key: bytes, nonce: bytes) -> bytes:
        out = bytearray(len(data))
        block_Count = (len(data) + 31) // 32
        ks = bytearray()
        for counter in range(block_Count):
            ks.extend(hmac.new(enc_key, nonce + counter.to_bytes(4, "big"), hashlib.sha256).digest())
        for i, b in enumerate(data):
            out[i] = b ^ ks[i]
        return bytes(out)

    def _seal(self, plaintext: str) -> str:
        nonce = secrets.token_bytes(16)
        enc_key, mac_key = self._derive_keys(nonce)
        pt_bytes = plaintext.encode("utf-8")
        ct_bytes = self._xor_keystream(pt_bytes, enc_key, nonce)
        tag = hmac.new(mac_key, nonce + ct_bytes, hashlib.sha256).hexdigest()
        return f"v1:{nonce.hex()}:{ct_bytes.hex()}:{tag}"

    def _open(self, token: str) -> str:
        parts = token.split(":")
        if len(parts) != 4 or parts[0] != "v1":
            raise ValueError("Invalid vault ciphertext format")
        nonce = bytes.fromhex(parts[1])
        ct_bytes = bytes.fromhex(parts[2])
        tag = parts[3]
        enc_key, mac_key = self._derive_keys(nonce)
        expected_tag = hmac.new(mac_key, nonce + ct_bytes, hashlib.sha256).hexdigest()
        if not hmac.compare_digest(tag, expected_tag):
            raise PermissionError("Vault ciphertext authentication failed (tampered or wrong key)")
        pt_bytes = self._xor_keystream(ct_bytes, enc_key, nonce)
        return pt_bytes.decode("utf-8")

    @staticmethod
    def _mask(val: str) -> str:
        return f"{val[:4]}{'*' * (len(val) - 4)}" if len(val) > 4 else "****"

    def set(self, key: str, value: str) -> None:
        self._store[key] = self._seal(value)

    def get(self, key: str) -> str | None:
        token = self._store.get(key)
        if token is None:
            return None
        return self._open(token)

    def raw_token(self, key: str) -> str | None:
        """Returns the raw encrypted token (`v1:...`) for verification that plaintext is never stored."""
        return self._store.get(key)

    def list_masked(self) -> dict[str, str]:
        out: dict[str, str] = {}
        for k in self._store:
            val = self.get(k)
            out[k] = self._mask(val) if val is not None else "****"
        return out

    def revoke(self, key: str) -> bool:
        if key in self._store:
            del self._store[key]
            return True
        return False


audit_log = AuditLog()
vault = SecretVault()
