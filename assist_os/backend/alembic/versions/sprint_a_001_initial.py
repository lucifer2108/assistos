"""
ASSIST OS — Sprint A · Database Migration
Creates: browser_sessions, knowledge_documents, agent_interactions,
         decision_records, policy_violations
Revision: sprint_a_001
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "sprint_a_001"
down_revision = None
branch_labels = ("sprint_a",)
depends_on = None


def upgrade() -> None:

    # ── browser_sessions ──────────────────────────────────────────────────────
    op.create_table(
        "browser_sessions",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("session_id", sa.String(64), unique=True, nullable=False, index=True),
        sa.Column("agent_id", sa.String(128), nullable=False, index=True),
        sa.Column("sandbox_id", sa.String(64), nullable=False),
        sa.Column("active_url", sa.Text, default=""),
        sa.Column("playbook_state", sa.String(32), default="idle"),
        sa.Column("command_count", sa.Integer, default=0),
        sa.Column("error_count", sa.Integer, default=0),
        sa.Column("ttl", sa.Integer, default=3600),
        sa.Column("metadata_json", postgresql.JSON, default={}),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column("last_activity", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column("closed_at", sa.DateTime(timezone=True), nullable=True),
    )

    # ── knowledge_documents ───────────────────────────────────────────────────
    op.create_table(
        "knowledge_documents",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("doc_id", sa.String(64), unique=True, nullable=False, index=True),
        sa.Column("source", sa.Text, nullable=False),
        sa.Column("collection", sa.String(128), default="default", index=True),
        sa.Column("doc_type", sa.String(64), default="unknown", index=True),
        sa.Column("quality_score", sa.Float, default=0.0),
        sa.Column("chunks_stored", sa.Integer, default=0),
        sa.Column("content_hash", sa.String(64), index=True, nullable=True),
        sa.Column("is_duplicate", sa.Boolean, default=False),
        sa.Column("pipeline_stages", postgresql.JSON, default=[]),
        sa.Column("errors", postgresql.JSON, default=[]),
        sa.Column("ingested_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )

    # ── agent_interactions ────────────────────────────────────────────────────
    op.create_table(
        "agent_interactions",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("interaction_id", sa.String(64), unique=True, nullable=False, index=True),
        sa.Column("agent_id", sa.String(128), nullable=False, index=True),
        sa.Column("agent_type", sa.String(64), nullable=False, index=True),
        sa.Column("session_id", sa.String(64), nullable=True, index=True),
        sa.Column("task", sa.Text, nullable=False),
        sa.Column("input_summary", sa.Text, default=""),
        sa.Column("output_summary", sa.Text, default=""),
        sa.Column("success", sa.Boolean, default=True),
        sa.Column("duration_s", sa.Float, default=0.0),
        sa.Column("provider_used", sa.String(64), default="ollama"),
        sa.Column("tokens_estimated", sa.Integer, default=0),
        sa.Column("knowledge_docs_referenced", postgresql.JSON, default=[]),
        sa.Column("metadata_json", postgresql.JSON, default={}),
        sa.Column("timestamp", sa.DateTime(timezone=True), server_default=sa.func.now(), index=True),
    )

    # ── decision_records ──────────────────────────────────────────────────────
    op.create_table(
        "decision_records",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("decision_id", sa.String(64), unique=True, nullable=False, index=True),
        sa.Column("decision_type", sa.String(64), nullable=False, index=True),
        sa.Column("agent_id", sa.String(128), nullable=False, index=True),
        sa.Column("session_id", sa.String(64), nullable=True),
        sa.Column("context", sa.Text, default=""),
        sa.Column("decision_made", sa.Text, nullable=False),
        sa.Column("reasoning_summary", sa.Text, default=""),  # str, not dict
        sa.Column("alternatives_considered", postgresql.JSON, default=[]),
        sa.Column("confidence", sa.Float, default=0.0),
        sa.Column("outcome", sa.String(32), default="pending", index=True),
        sa.Column("outcome_notes", sa.Text, default=""),
        sa.Column("metadata_json", postgresql.JSON, default={}),
        sa.Column("timestamp", sa.DateTime(timezone=True), server_default=sa.func.now(), index=True),
        sa.Column("revised_at", sa.DateTime(timezone=True), nullable=True),
    )

    # ── policy_violations ─────────────────────────────────────────────────────
    op.create_table(
        "policy_violations",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("violation_id", sa.String(64), unique=True, nullable=False, index=True),
        sa.Column("policy_id", sa.String(64), nullable=False, index=True),
        sa.Column("agent_id", sa.String(128), nullable=False, index=True),
        sa.Column("action", sa.String(128), nullable=False),
        sa.Column("reason", sa.Text, nullable=False),
        sa.Column("risk_level", sa.String(16), nullable=False, index=True),
        sa.Column("payload_masked", postgresql.JSON, default={}),
        sa.Column("timestamp", sa.DateTime(timezone=True), server_default=sa.func.now(), index=True),
    )

    # ── Indexes for common query patterns ─────────────────────────────────────
    op.create_index("ix_agent_interactions_agent_type_ts",
                    "agent_interactions", ["agent_type", "timestamp"])
    op.create_index("ix_decision_records_type_confidence",
                    "decision_records", ["decision_type", "confidence"])
    op.create_index("ix_policy_violations_agent_ts",
                    "policy_violations", ["agent_id", "timestamp"])
    op.create_index("ix_knowledge_documents_collection_type",
                    "knowledge_documents", ["collection", "doc_type"])


def downgrade() -> None:
    op.drop_table("policy_violations")
    op.drop_table("decision_records")
    op.drop_table("agent_interactions")
    op.drop_table("knowledge_documents")
    op.drop_table("browser_sessions")
