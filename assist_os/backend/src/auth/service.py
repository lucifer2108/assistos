import uuid
from datetime import datetime, timedelta, timezone
from typing import Any
from src.auth.models import User
from src.auth.schemas import UserCreate
from src.auth.utils import hash_password, verify_password
from src.auth.config import auth_settings
from src.auth.utils import jwt_encode

try:
    from sqlalchemy.ext.asyncio import AsyncSession
    from sqlalchemy import select
    _HAS_SQLALCHEMY = True
except ImportError:
    AsyncSession = Any  # type: ignore
    _HAS_SQLALCHEMY = False

# In-memory user store fallback when SQLAlchemy/DB is not used
_MEM_USERS: dict[uuid.UUID, User] = {}


async def get_user_by_id(db: AsyncSession, user_id: uuid.UUID) -> User | None:
    if _HAS_SQLALCHEMY and db is not None and hasattr(db, "execute"):
        result = await db.execute(select(User).where(User.id == user_id))
        return result.scalar_one_or_none()
    return _MEM_USERS.get(user_id)


async def get_user_by_email(db: AsyncSession, email: str) -> User | None:
    if _HAS_SQLALCHEMY and db is not None and hasattr(db, "execute"):
        result = await db.execute(select(User).where(User.email == email))
        return result.scalar_one_or_none()
    for u in _MEM_USERS.values():
        if u.email == email:
            return u
    return None


async def create_user(db: AsyncSession, user_data: UserCreate) -> User:
    new_user = User(
        first_name=user_data.first_name,
        username=user_data.username,
        email=user_data.email,
        age=user_data.age,
        role=getattr(user_data, "role", "operator") or "operator",
        hashed_password=hash_password(user_data.password),
        id=uuid.uuid4(),
        is_active=True,
        created_at=datetime.now(timezone.utc),
    )
    if _HAS_SQLALCHEMY and db is not None and hasattr(db, "add"):
        db.add(new_user)
        await db.commit()
        await db.refresh(new_user)
        return new_user
    # Check duplicate username in fallback store
    for u in _MEM_USERS.values():
        if u.username == new_user.username or u.email == new_user.email:
            raise ValueError("Duplicate user")
    _MEM_USERS[new_user.id] = new_user
    return new_user


async def authenticate_user(db: AsyncSession, email: str, password: str) -> User | None:
    user = await get_user_by_email(db, email)
    if not user or not verify_password(password, user.hashed_password):
        return None
    return user


def create_access_token(
    subject: str,
    role: str = "operator",
    expires_delta: timedelta = timedelta(hours=24),
) -> str:
    expire = datetime.now(timezone.utc) + expires_delta
    payload = {"sub": subject, "role": role, "exp": expire}
    return jwt_encode(payload, auth_settings.JWT_SECRET, algorithm=auth_settings.JWT_ALG)
