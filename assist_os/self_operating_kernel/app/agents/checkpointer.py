import copy
import time
from typing import Any
from app.agents.state import AgentState

# Postgres DDL schema for production deployment
POSTGRES_SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS agent_sessions (
    session_id TEXT PRIMARY KEY,
    trace_id TEXT NOT NULL,
    goal TEXT NOT NULL,
    status TEXT NOT NULL,
    current_node TEXT,
    state JSONB NOT NULL,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS agent_checkpoints (
    id BIGSERIAL PRIMARY KEY,
    session_id TEXT NOT NULL REFERENCES agent_sessions(session_id) ON DELETE CASCADE,
    node_name TEXT NOT NULL,
    step_index INT NOT NULL,
    state JSONB NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
"""

class Checkpointer:
    """Full-state JSONB checkpointer per node with in-memory store for single-node/unit tests."""
    def __init__(self) -> None:
        self._sessions: dict[str, dict[str, Any]] = {}
        self._checkpoints: dict[str, list[dict[str, Any]]] = {}

    def save(self, session_id: str, node_name: str, state: AgentState) -> dict[str, Any]:
        snapshot = copy.deepcopy(dict(state))
        now = time.time()
        self._sessions[session_id] = {
            "session_id": session_id,
            "trace_id": snapshot.get("trace_id", "-"),
            "goal": snapshot.get("goal", ""),
            "status": snapshot.get("status", "running"),
            "current_node": node_name,
            "state": snapshot,
            "updated_at": now,
        }
        entry = {
            "session_id": session_id,
            "node_name": node_name,
            "step_index": snapshot.get("current_step_index", 0),
            "state": snapshot,
            "created_at": now,
        }
        self._checkpoints.setdefault(session_id, []).append(entry)
        return entry

    def load_latest(self, session_id: str) -> dict[str, Any] | None:
        sess = self._sessions.get(session_id)
        if not sess:
            return None
        return copy.deepcopy(sess)

    def list_checkpoints(self, session_id: str) -> list[dict[str, Any]]:
        return copy.deepcopy(self._checkpoints.get(session_id, []))

    def list_sessions(self) -> list[dict[str, Any]]:
        return [copy.deepcopy(v) for v in self._sessions.values()]

default_checkpointer = Checkpointer()
