import uuid

try:
    from sqlalchemy import String, Text, ForeignKey
    from sqlalchemy.orm import Mapped, mapped_column, relationship
    from sqlalchemy.dialects.postgresql import UUID
    from src.core.database import Base

    class Post(Base):
        __tablename__ = "post"

        id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
        title: Mapped[str] = mapped_column(String(255), nullable=False)
        content: Mapped[str] = mapped_column(Text, nullable=False)
        owner_id: Mapped[uuid.UUID] = mapped_column(
            ForeignKey("user.id", ondelete="CASCADE"), nullable=False
        )

        owner = relationship("User", backref="posts")
except ImportError:
    class Post:  # type: ignore[no-redef]
        def __init__(self, title: str, content: str, owner_id: uuid.UUID):
            self.id = uuid.uuid4()
            self.title = title
            self.content = content
            self.owner_id = owner_id
            self.owner = None
