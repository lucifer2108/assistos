import uuid
from typing import Any
from app.agents.state import AgentState
from app.agents.graph import AgentGraph
from app.agents.checkpointer import default_checkpointer
from app.core.logging import new_trace_id
from app.services import ryaag, llm

_GRAPHS: dict[str, AgentGraph] = {}

def build_default_goal_graph() -> AgentGraph:
    g = AgentGraph(name="assist_goal_pipeline", max_iterations=10)

    def node_clarity(state: AgentState) -> AgentState:
        goal = state.get("goal", "")
        state.setdefault("artifacts", {})["clarity"] = {
            "goal_normalized": goal.strip(),
            "model": llm.select_model("chat"),
        }
        state["plan"] = ["clarity", "context_lookup", "synthesize", "verify"]
        return state

    def node_context(state: AgentState) -> AgentState:
        goal = state.get("goal", "")
        hits = ryaag.query(goal, top_k=3)
        state.setdefault("artifacts", {})["ryaag_hits"] = hits
        return state

    def node_synthesize(state: AgentState) -> AgentState:
        hits = state.get("artifacts", {}).get("ryaag_hits", [])
        coding_model = llm.select_model("coding")
        state.setdefault("artifacts", {})["synthesis"] = {
            "model_used": coding_model,
            "context_chunks_used": len(hits),
            "summary": f"Synthesized execution plan for: {state.get('goal', '')}",
        }
        return state

    def node_verify(state: AgentState) -> AgentState:
        state.setdefault("artifacts", {})["verified"] = True
        return state

    g.add_node("clarity", node_clarity)
    g.add_node("context_lookup", node_context)
    g.add_node("synthesize", node_synthesize)
    g.add_node("verify", node_verify)
    g.add_edge("clarity", "context_lookup")
    g.add_edge("context_lookup", "synthesize")
    g.add_edge("synthesize", "verify")
    g.add_edge("verify", "END")
    return g.compile()

def register_graph(graph: AgentGraph) -> None:
    _GRAPHS[graph.name] = graph

DEFAULT_GRAPH = "assist_goal_pipeline"

def get_graph(name: str = DEFAULT_GRAPH) -> AgentGraph:
    if name not in _GRAPHS:
        if name != DEFAULT_GRAPH:
            raise KeyError(f"Unknown graph: {name!r}")
        _GRAPHS[DEFAULT_GRAPH] = build_default_goal_graph()
    return _GRAPHS[name]

def start(goal: str, graph_name: str = "assist_goal_pipeline", initial_artifacts: dict[str, Any] | None = None) -> AgentState:
    session_id = f"sess_{uuid.uuid4().hex[:12]}"
    trace_id = new_trace_id()
    state: AgentState = {
        "session_id": session_id,
        "trace_id": trace_id,
        "goal": goal,
        "plan": [],
        "current_step_index": 0,
        "current_node": "",
        "artifacts": initial_artifacts or {},
        "attempts": 1,
        "status": "pending",
        "human_gate": None,
        "error": None,
    }
    graph = get_graph(graph_name)
    state["artifacts"]["graph_name"] = graph_name
    return graph.invoke(state)

def resume(session_id: str) -> AgentState:
    saved = default_checkpointer.load_latest(session_id)
    if not saved:
        raise KeyError(f"Unknown session_id: {session_id}")
    graph_name = saved["state"].get("artifacts", {}).get("graph_name", "assist_goal_pipeline")
    graph = get_graph(graph_name)
    return graph.resume(session_id)

def resolve_gate(session_id: str, response: str, reason: str = "") -> AgentState:
    saved = default_checkpointer.load_latest(session_id)
    if not saved:
        raise KeyError(f"Unknown session_id: {session_id}")
    state: AgentState = saved["state"]
    gate = state.get("human_gate") or {}
    if state.get("status") != "waiting_human" or gate.get("status") != "pending":
        raise ValueError(f"Session {session_id!r} has no pending human gate (status={state.get('status')!r})")
    decision = response.strip().lower()
    if decision not in ("approve", "approved", "accept", "reject", "rejected", "deny"):
        raise ValueError(f"Unknown gate response {response!r}; use 'approve' or 'reject'")
    if decision in ("approve", "approved", "accept"):
        gate["status"] = "approved"
        gate["reason"] = reason or "Approved by operator"
        state["human_gate"] = gate
        default_checkpointer.save(session_id, saved["current_node"], state)
        return resume(session_id)
    else:
        gate["status"] = "rejected"
        gate["reason"] = reason or "Rejected by operator"
        state["human_gate"] = gate
        state["status"] = "failed"
        state["error"] = f"Gate rejected: {gate['reason']}"
        default_checkpointer.save(session_id, saved["current_node"], state)
        return state

def get_status(session_id: str) -> dict[str, Any]:
    saved = default_checkpointer.load_latest(session_id)
    if not saved:
        raise KeyError(f"Unknown session_id: {session_id}")
    checkpoints = default_checkpointer.list_checkpoints(session_id)
    graph_name = saved["state"].get("artifacts", {}).get("graph_name", "assist_goal_pipeline")
    graph = get_graph(graph_name)
    return {
        "session": saved,
        "checkpoints": checkpoints,
        "graph": graph.describe(),
    }
