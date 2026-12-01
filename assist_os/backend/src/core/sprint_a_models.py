"""
ASSIST OS — Sprint A · Database Models
PostgreSQL tables:
  browser_sessions    — persistent browser session state
  knowledge_documents — ingested document metadata
  agent_interactions  — team brain interaction log
  decision_records    — team brain decision log
  policy_violations   — governance violation log
"""
import uuid
from datetime import datetime
from sqlalchemy import String, Boolean, Float, Integer, Text, DateTime, JSON, func
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.dialects.postgresql import UUID

try:
    from src.core.database import Base
except ImportError:
    from sqlalchemy.orm import DeclarativeBase
    class Base(DeclarativeBase):
        pass


# ── Browser Sessions ──────────────────────────────────────────────────────────
class BrowserSession(Base):
    __tablename__ = "browser_sessions"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    session_id: Mapped[str] = mapped_column(String(64), unique=True, index=True, nullable=False)
    agent_id: Mapped[str] = mapped_column(String(128), index=True, nullable=False)
    sandbox_id: Mapped[str] = mapped_column(String(64), nullable=False)
    active_url: Mapped[str] = mapped_column(Text, default="")
    playbook_state: Mapped[str] = mapped_column(String(32), default="idle")
    command_count: Mapped[int] = mapped_column(Integer, default=0)
    error_count: Mapped[int] = mapped_column(Integer, default=0)
    ttl: Mapped[int] = mapped_column(Integer, default=3600)
    metadata_json: Mapped[dict] = mapped_column(JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())
    last_activity: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    closed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


# ── Knowledge Documents ───────────────────────────────────────────────────────
class KnowledgeDocument(Base):
    __tablename__ = "knowledge_documents"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    doc_id: Mapped[str] = mapped_column(String(64), unique=True, index=True, nullable=False)
    source: Mapped[str] = mapped_column(Text, nullable=False)
    collection: Mapped[str] = mapped_column(String(128), index=True, default="default")
    doc_type: Mapped[str] = mapped_column(String(64), index=True, default="unknown")
    quality_score: Mapped[float] = mapped_column(Float, default=0.0)
    chunks_stored: Mapped[int] = mapped_column(Integer, default=0)
    content_hash: Mapped[str] = mapped_column(String(64), index=True, nullable=True)
    is_duplicate: Mapped[bool] = mapped_column(Boolean, default=False)
    pipeline_stages: Mapped[list] = mapped_column(JSON, default=list)
    errors: Mapped[list] = mapped_column(JSON, default=list)
    ingested_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


# ── Agent Interactions ────────────────────────────────────────────────────────
class AgentInteractionDB(Base):
    __tablename__ = "agent_interactions"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    interaction_id: Mapped[str] = mapped_column(String(64), unique=True, index=True, nullable=False)
    agent_id: Mapped[str] = mapped_column(String(128), index=True, nullable=False)
    agent_type: Mapped[str] = mapped_column(String(64), index=True, nullable=False)
    session_id: Mapped[str | None] = mapped_column(String(64), index=True, nullable=True)
    task: Mapped[str] = mapped_column(Text, nullable=False)
    input_summary: Mapped[str] = mapped_column(Text, default="")
    output_summary: Mapped[str] = mapped_column(Text, default="")
    success: Mapped[bool] = mapped_column(Boolean, default=True)
    duration_s: Mapped[float] = mapped_column(Float, default=0.0)
    provider_used: Mapped[str] = mapped_column(String(64), default="ollama")
    tokens_estimated: Mapped[int] = mapped_column(Integer, default=0)
    knowledge_docs_referenced: Mapped[list] = mapped_column(JSON, default=list)
    metadata_json: Mapped[dict] = mapped_column(JSON, default=dict)
    timestamp: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), index=True)


# ── Decision Records ──────────────────────────────────────────────────────────
class DecisionRecordDB(Base):
    __tablename__ = "decision_records"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    decision_id: Mapped[str] = mapped_column(String(64), unique=True, index=True, nullable=False)
    decision_type: Mapped[str] = mapped_column(String(64), index=True, nullable=False)
    agent_id: Mapped[str] = mapped_column(String(128), index=True, nullable=False)
    session_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    context: Mapped[str] = mapped_column(Text, default="")
    decision_made: Mapped[str] = mapped_column(Text, nullable=False)
    # Per blueprint review: reasoning_summary (str) + metadata (dict), NOT reasoning_trace (dict)
    reasoning_summary: Mapped[str] = mapped_column(Text, default="")
    alternatives_considered: Mapped[list] = mapped_column(JSON, default=list)
    confidence: Mapped[float] = mapped_column(Float, default=0.0)
    outcome: Mapped[str] = mapped_column(String(32), default="pending", index=True)
    outcome_notes: Mapped[str] = mapped_column(Text, default="")
    metadata_json: Mapped[dict] = mapped_column(JSON, default=dict)
    timestamp: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), index=True)
    revised_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


# ── Policy Violations ─────────────────────────────────────────────────────────
class PolicyViolationDB(Base):
    __tablename__ = "policy_violations"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    violation_id: Mapped[str] = mapped_column(String(64), unique=True, index=True, nullable=False)
    policy_id: Mapped[str] = mapped_column(String(64), index=True, nullable=False)
    agent_id: Mapped[str] = mapped_column(String(128), index=True, nullable=False)
    action: Mapped[str] = mapped_column(String(128), nullable=False)
    reason: Mapped[str] = mapped_column(Text, nullable=False)
    risk_level: Mapped[str] = mapped_column(String(16), index=True, nullable=False)
    payload_masked: Mapped[dict] = mapped_column(JSON, default=dict)
    timestamp: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), index=True)
