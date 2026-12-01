from typing import Callable, Any
from app.agents.state import AgentState
from app.agents.checkpointer import Checkpointer, default_checkpointer

NodeFn = Callable[[AgentState], AgentState]
ConditionFn = Callable[[AgentState], str]

class AgentGraph:
    def __init__(
        self,
        name: str = "default",
        max_iterations: int | None = None,
        checkpointer: Checkpointer | None = None,
    ) -> None:
        self.name = name
        self.max_iterations = max_iterations
        self.checkpointer = checkpointer or default_checkpointer
        self.nodes: dict[str, NodeFn] = {}
        self.edges: dict[str, str] = {}
        self.conditional_edges: dict[str, tuple[ConditionFn, dict[str, str]]] = {}
        self.entry_point: str | None = None
        self._compiled: bool = False

    def add_node(self, name: str, fn: NodeFn) -> "AgentGraph":
        self.nodes[name] = fn
        if self.entry_point is None:
            self.entry_point = name
        return self

    def set_entry_point(self, name: str) -> "AgentGraph":
        self.entry_point = name
        return self

    def add_edge(self, src: str, dst: str) -> "AgentGraph":
        self.edges[src] = dst
        return self

    def add_conditional_edge(
        self, src: str, condition: ConditionFn, mapping: dict[str, str]
    ) -> "AgentGraph":
        self.conditional_edges[src] = (condition, mapping)
        return self

    def _has_cycle(self) -> bool:
        visited: set[str] = set()
        stack: set[str] = set()

        def neighbors(n: str) -> list[str]:
            out: list[str] = []
            if n in self.edges and self.edges[n] != "END":
                out.append(self.edges[n])
            if n in self.conditional_edges:
                _, mapping = self.conditional_edges[n]
                for target in mapping.values():
                    if target != "END":
                        out.append(target)
            return out

        def dfs(node: str) -> bool:
            visited.add(node)
            stack.add(node)
            for nxt in neighbors(node):
                if nxt not in visited:
                    if dfs(nxt):
                        return True
                elif nxt in stack:
                    return True
            stack.remove(node)
            return False

        for n in self.nodes:
            if n not in visited:
                if dfs(n):
                    return True
        return False

    def compile(self) -> "AgentGraph":
        if not self.nodes or not self.entry_point:
            raise ValueError("Graph must have at least one node and an entry point")
        for src, dst in self.edges.items():
            if src not in self.nodes:
                raise ValueError(f"Unknown source node: {src}")
            if dst != "END" and dst not in self.nodes:
                raise ValueError(f"Unknown destination node: {dst}")
        for src, (_, mapping) in self.conditional_edges.items():
            if src not in self.nodes:
                raise ValueError(f"Unknown conditional source node: {src}")
            for dst in mapping.values():
                if dst != "END" and dst not in self.nodes:
                    raise ValueError(f"Unknown conditional destination node: {dst}")

        if self._has_cycle() and (self.max_iterations is None or self.max_iterations <= 0):
            raise ValueError(
                "Cyclic graph detected without a positive max_iterations guard"
            )
        self._compiled = True
        return self

    def _next_node(self, current: str, state: AgentState) -> str:
        if current in self.conditional_edges:
            cond_fn, mapping = self.conditional_edges[current]
            key = cond_fn(state)
            if key not in mapping:
                raise ValueError(f"Condition returned unmapped key {key!r} at node {current!r}")
            return mapping[key]
        return self.edges.get(current, "END")

    def invoke(self, state: AgentState, start_at: str | None = None) -> AgentState:
        if not self._compiled:
            self.compile()
        session_id = state.get("session_id", "default-session")
        current = start_at or self.entry_point
        assert current is not None
        iterations = 0
        limit = self.max_iterations or (len(self.nodes) * 4 + 10)

        state["status"] = "running"
        state.pop("failed_node", None)
        state["error"] = None
        while current != "END":
            iterations += 1
            if iterations > limit:
                state["status"] = "failed"
                state["error"] = f"max_iterations ({limit}) exceeded"
                self.checkpointer.save(session_id, current, state)
                raise RuntimeError(state["error"])

            state["current_node"] = current
            fn = self.nodes[current]
            try:
                state = fn(state)
            except Exception as exc:
                state["status"] = "failed"
                state["error"] = f"node {current!r} raised {type(exc).__name__}: {exc}"
                state["failed_node"] = current
                self.checkpointer.save(session_id, current, state)
                raise
            state["current_step_index"] = state.get("current_step_index", 0) + 1

            # Check if node triggered a human gate
            if state.get("human_gate") and state["human_gate"].get("status") == "pending":
                state["status"] = "waiting_human"
                self.checkpointer.save(session_id, current, state)
                return state

            nxt = self._next_node(current, state)
            state["current_node"] = nxt
            if nxt == "END":
                state["status"] = "completed"
            self.checkpointer.save(session_id, current, state)
            current = nxt

        return state

    def resume(self, session_id: str) -> AgentState:
        if not self._compiled:
            self.compile()
        saved = self.checkpointer.load_latest(session_id)
        if not saved:
            raise KeyError(f"Session {session_id!r} not found")
        state: AgentState = saved["state"]
        if state.get("status") == "completed":
            return state
        if state.get("status") == "failed":
            # Terminal (e.g. rejected human gate) unless a node crashed - then retry that node.
            failed_node = state.get("failed_node")
            if not failed_node:
                return state
            return self.invoke(state, start_at=failed_node)
        if state.get("status") == "waiting_human":
            gate = state.get("human_gate") or {}
            if gate.get("status") == "rejected":
                state["status"] = "failed"
                state["error"] = f"Human gate rejected: {gate.get('reason', 'rejected')}"
                self.checkpointer.save(session_id, saved["current_node"], state)
                return state
            if gate.get("status") != "approved":
                return state

        last_completed_node = saved["current_node"]
        next_node = self._next_node(last_completed_node, state)
        if next_node == "END":
            state["status"] = "completed"
            self.checkpointer.save(session_id, last_completed_node, state)
            return state
        return self.invoke(state, start_at=next_node)

    def describe(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "entry_point": self.entry_point,
            "nodes": list(self.nodes.keys()),
            "edges": self.edges,
            "conditional_edges": {
                k: list(v[1].values()) for k, v in self.conditional_edges.items()
            },
            "max_iterations": self.max_iterations,
        }
