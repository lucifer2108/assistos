from typing import Any, TypedDict, Literal

AgentStatus = Literal["pending", "running", "waiting_human", "completed", "failed"]

class AgentState(TypedDict, total=False):
    session_id: str
    trace_id: str
    goal: str
    plan: list[str]
    current_step_index: int
    current_node: str
    artifacts: dict[str, Any]
    attempts: int
    status: AgentStatus
    human_gate: dict[str, Any] | None
    error: str | None
    failed_node: str | None
