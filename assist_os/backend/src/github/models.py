"""
ASSIST OS — GitHub Domain Models (v3.0)
SQLAlchemy 2.0 strict-typed schema for repository metadata persistence.
Uses JSONB on PostgreSQL with automatic JSON variant on SQLite for test compatibility.
"""
import uuid
from datetime import datetime
from sqlalchemy import String, DateTime, JSON, func, Index
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.dialects.postgresql import UUID, JSONB
from src.core.database import Base

JSONBCompat = JSON().with_variant(JSONB(), "postgresql")


class Repository(Base):
    """
    Persists GitHub repository metadata and raw API payloads.
    """
    __tablename__ = "repository"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    owner_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
        index=True,
        comment="FK to user — not enforced at DB level to allow standalone nodes",
    )
    repo_url: Mapped[str] = mapped_column(
        String(512), unique=True, nullable=False,
        comment="Canonical GitHub HTTPS URL used for git clone operations",
    )
    full_name: Mapped[str | None] = mapped_column(
        String(255), nullable=True, index=True,
        comment="owner/repo format, e.g. torvalds/linux",
    )
    default_branch: Mapped[str] = mapped_column(
        String(128), nullable=False, default="main"
    )
    primary_language: Mapped[str | None] = mapped_column(String(64), nullable=True)
    stars: Mapped[int] = mapped_column(default=0)
    is_private: Mapped[bool] = mapped_column(default=False)
    is_indexed: Mapped[bool] = mapped_column(
        default=False,
        comment="True once source code has been chunked and embedded into ChromaDB",
    )
    index_status: Mapped[str] = mapped_column(
        String(32), default="pending",
        comment="pending | indexing | complete | failed",
    )
    metadata_payload: Mapped[dict | None] = mapped_column(
        JSONBCompat, nullable=True,
        comment="Raw GitHub API response.",
    )
    last_synced_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True,
        comment="Staleness timestamp — agents re-sync if > threshold",
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )

    chunks: Mapped[list["RepositoryChunk"]] = relationship(
        "RepositoryChunk",
        back_populates="repository",
        primaryjoin="Repository.id == foreign(RepositoryChunk.repository_id)",
        cascade="all, delete-orphan",
    )

    __table_args__ = (
        Index("ix_repository_metadata_gin", "metadata_payload", postgresql_using="gin"),
    )


class RepositoryChunk(Base):
    """
    Tracks file chunks that have been embedded and stored in ChromaDB.
    """
    __tablename__ = "repository_chunk"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    repository_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
        index=True,
    )
    chroma_id: Mapped[str] = mapped_column(
        String(255), unique=True, nullable=False,
        comment="ChromaDB document ID for direct retrieval",
    )
    file_path: Mapped[str] = mapped_column(String(512), nullable=False)
    language: Mapped[str | None] = mapped_column(String(64), nullable=True)
    chunk_index: Mapped[int] = mapped_column(default=0)
    token_count: Mapped[int] = mapped_column(default=0)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )

    repository: Mapped["Repository"] = relationship(
        "Repository",
        back_populates="chunks",
        primaryjoin="Repository.id == foreign(RepositoryChunk.repository_id)",
    )
