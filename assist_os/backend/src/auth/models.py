import uuid
from datetime import datetime, timezone

try:
    from sqlalchemy import String, Boolean, DateTime, func
    from sqlalchemy.orm import Mapped, mapped_column
    from sqlalchemy.dialects.postgresql import UUID
    from src.core.database import Base

    class User(Base):
        __tablename__ = "user"

        id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
        first_name: Mapped[str] = mapped_column(String(128), nullable=False)
        username: Mapped[str] = mapped_column(String(128), unique=True, index=True, nullable=False)
        email: Mapped[str] = mapped_column(String(255), unique=True, index=True, nullable=False)
        hashed_password: Mapped[str] = mapped_column(String(255), nullable=False)
        age: Mapped[int] = mapped_column(nullable=False)
        role: Mapped[str] = mapped_column(String(32), default="operator", server_default="operator", nullable=False)
        is_active: Mapped[bool] = mapped_column(Boolean, default=True)
        created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
except ImportError:
    class User:  # type: ignore[no-redef]
        def __init__(self, first_name: str, username: str, email: str, age: int, hashed_password: str, role: str = "operator", is_active: bool = True):
            self.id = uuid.uuid4()
            self.first_name = first_name
            self.username = username
            self.email = email
            self.age = age
            self.hashed_password = hashed_password
            self.role = role
            self.is_active = is_active
            self.created_at = datetime.now(timezone.utc)
