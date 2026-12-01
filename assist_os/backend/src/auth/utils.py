import base64
import hashlib
import hmac
import json
import secrets
import time
from datetime import datetime, timezone
from typing import Any

try:
    from passlib.context import CryptContext
    pwd_context = CryptContext(
        schemes=["bcrypt"],
        deprecated="auto",
        bcrypt__rounds=12,
    )
    _HAS_PASSLIB = True
except ImportError:
    pwd_context = None
    _HAS_PASSLIB = False

try:
    import jwt as _pyjwt
    from jwt.exceptions import InvalidTokenError as InvalidTokenError  # noqa: F401
    _HAS_PYJWT = True
except ImportError:
    _pyjwt = None
    _HAS_PYJWT = False

    class InvalidTokenError(Exception):  # type: ignore[no-redef]
        pass


def hash_password(password: str) -> str:
    """Hashes a plain-text password using bcrypt (or PBKDF2-HMAC-SHA256 fallback if passlib is absent)."""
    if _HAS_PASSLIB and pwd_context is not None:
        return pwd_context.hash(password)
    salt = secrets.token_hex(16)
    dk = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt.encode("utf-8"), 100_000).hex()
    return f"pbkdf2_sha256${salt}${dk}"


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """Verifies a plain password against the stored hash using constant-time evaluation."""
    if hashed_password.startswith("pbkdf2_sha256$"):
        parts = hashed_password.split("$")
        if len(parts) != 3:
            return False
        _, salt, expected = parts
        dk = hashlib.pbkdf2_hmac("sha256", plain_password.encode("utf-8"), salt.encode("utf-8"), 100_000).hex()
        return hmac.compare_digest(dk, expected)
    if _HAS_PASSLIB and pwd_context is not None:
        return pwd_context.verify(plain_password, hashed_password)
    return False


def _b64url_encode(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


def _b64url_decode(s: str) -> bytes:
    pad = "=" * (-len(s) % 4)
    return base64.urlsafe_b64decode(s + pad)


def jwt_encode(payload: dict[str, Any], secret: str, algorithm: str = "HS256") -> str:
    if _HAS_PYJWT and _pyjwt is not None:
        return _pyjwt.encode(payload, secret, algorithm=algorithm)
    body = dict(payload)
    if isinstance(body.get("exp"), datetime):
        body["exp"] = int(body["exp"].replace(tzinfo=timezone.utc).timestamp())
    header_b64 = _b64url_encode(json.dumps({"alg": algorithm, "typ": "JWT"}, separators=(",", ":")).encode("utf-8"))
    payload_b64 = _b64url_encode(json.dumps(body, separators=(",", ":")).encode("utf-8"))
    signing_input = f"{header_b64}.{payload_b64}".encode("ascii")
    sig = hmac.new(secret.encode("utf-8"), signing_input, hashlib.sha256).digest()
    return f"{header_b64}.{payload_b64}.{_b64url_encode(sig)}"


def jwt_decode(token: str, secret: str, algorithms: list[str] | None = None, options: dict[str, Any] | None = None) -> dict[str, Any]:
    if _HAS_PYJWT and _pyjwt is not None:
        return _pyjwt.decode(token, secret, algorithms=algorithms or ["HS256"], options=options)
    try:
        parts = token.split(".")
        if len(parts) != 3:
            raise InvalidTokenError("Malformed JWT")
        header_b64, payload_b64, sig_b64 = parts
        signing_input = f"{header_b64}.{payload_b64}".encode("ascii")
        expected_sig = hmac.new(secret.encode("utf-8"), signing_input, hashlib.sha256).digest()
        actual_sig = _b64url_decode(sig_b64)
        if not hmac.compare_digest(expected_sig, actual_sig):
            raise InvalidTokenError("Invalid signature")
        payload = json.loads(_b64url_decode(payload_b64).decode("utf-8"))
        req_fields = (options or {}).get("require", [])
        for f in req_fields:
            if f not in payload:
                raise InvalidTokenError(f"Missing required claim: {f}")
        if "exp" in payload and float(payload["exp"]) < time.time():
            raise InvalidTokenError("Token has expired")
        return payload
    except InvalidTokenError:
        raise
    except Exception as exc:
        raise InvalidTokenError(str(exc)) from exc
