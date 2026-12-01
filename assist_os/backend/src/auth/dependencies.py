import uuid
from typing import Any
from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from src.auth.utils import jwt_decode, InvalidTokenError
from src.core.database import get_db, AsyncSession
from src.auth.config import auth_settings
from src.auth.service import get_user_by_id
from src.auth.models import User

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/auth/token")


async def parse_jwt_data(token: str = Depends(oauth2_scheme)) -> dict[str, Any]:
    """Decodes and validates the JWT token."""
    try:
        payload = jwt_decode(
            token,
            auth_settings.JWT_SECRET,
            algorithms=[auth_settings.JWT_ALG],
            options={"require": ["exp", "sub"]},
        )
    except InvalidTokenError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid credentials supplied in request",
            headers={"WWW-Authenticate": "Bearer"},
        ) from exc
    return {
        "user_id": payload.get("sub"),
        "role": payload.get("role", "operator"),
    }


async def get_current_active_user(
    token_data: dict[str, Any] = Depends(parse_jwt_data),
    db: AsyncSession = Depends(get_db),
) -> User:
    """Chained dependency: resolves parsed token -> DB user lookup -> active check."""
    user_id_str = token_data.get("user_id")
    if not user_id_str:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid token architecture"
        )

    try:
        user_id = uuid.UUID(str(user_id_str))
    except ValueError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid token architecture",
            headers={"WWW-Authenticate": "Bearer"},
        )
    user = await get_user_by_id(db, user_id)
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User not found",
            headers={"WWW-Authenticate": "Bearer"},
        )
    if not user.is_active:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Inactive user")

    return user


# Backwards-compatible aliases
DbSessionDep = AsyncSession
TokenDep = str
TokenDataDep = dict[str, Any]
CurrentUserDep = User


async def require_authenticated_user(
    token_data: dict[str, Any] = Depends(parse_jwt_data),
) -> dict[str, Any]:
    """Lightweight JWT gate for operational API routers."""
    if not token_data or not token_data.get("user_id"):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return token_data


async def require_admin_user(
    token_data: dict[str, Any] = Depends(parse_jwt_data),
) -> dict[str, Any]:
    """Requires a valid JWT whose server-signed role claim is admin."""
    claims = await require_authenticated_user(token_data)
    if claims.get("role") != "admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Admin role required for this endpoint",
        )
    return claims
