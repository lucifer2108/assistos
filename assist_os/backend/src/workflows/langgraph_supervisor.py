"""
ASSIST OS — LangGraph Supervisor (Step 7)
Orchestrates agent workflows as stateful graphs.
Routes tasks dynamically to Planner → Coder → Executor → Memory.
"""
import os
from typing import TypedDict, Annotated, Literal
from src.agents.registry import registry
from src.memory.memory_manager import MemoryManager

# LangGraph import with graceful fallback
try:
    from langgraph.graph import StateGraph, END
    from langgraph.graph.message import add_messages
    LANGGRAPH_AVAILABLE = True
except ImportError:
    LANGGRAPH_AVAILABLE = False


# ── State Schema ──────────────────────────────────────────────────────────────
class SupervisorState(TypedDict):
    goal: str
    plan: list[dict]
    current_step: int
    code: str
    execution_result: dict
    memory_context: str
    final_output: str
    provider: str
    errors: list[str]


# ── Node Functions ────────────────────────────────────────────────────────────
async def memory_recall_node(state: SupervisorState) -> SupervisorState:
    """Recalls relevant context from vector memory before planning."""
    mm = MemoryManager(collection="default")
    context = await mm.recall_as_context(state["goal"], top_k=3)
    return {**state, "memory_context": context}


async def planner_node(state: SupervisorState) -> SupervisorState:
    """Decomposes goal into subtasks using PlannerAgent."""
    from src.agents.planner import PlannerAgent
    planner = PlannerAgent(provider=state.get("provider", "ollama"))
    plan = await planner.decompose(state["goal"])
    return {**state, "plan": plan, "current_step": 0}


async def coder_node(state: SupervisorState) -> SupervisorState:
    """Generates code for the current subtask."""
    from src.agents.coder import CoderAgent
    if not state["plan"]:
        return state
    step = state["plan"][state["current_step"]]
    coder = CoderAgent(provider=state.get("provider", "groq"))
    result = await coder.generate(step["description"])
    return {**state, "code": result["code"]}


async def executor_node(state: SupervisorState) -> SupervisorState:
    """Executes generated code and captures results."""
    from src.agents.executor import ExecutorAgent
    from src.agents.coder import CoderAgent
    executor = ExecutorAgent()
    coder = CoderAgent(provider=state.get("provider", "groq"))
    result = await executor.run_and_fix(state["code"], coder_agent=coder)
    return {**state, "execution_result": result}


async def memory_store_node(state: SupervisorState) -> SupervisorState:
    """Stores successful results into long-term vector memory."""
    if state["execution_result"].get("success"):
        mm = MemoryManager(collection="episodic")
        await mm.remember(
            f"Goal: {state['goal']}\nCode: {state['code']}\n"
            f"Output: {state['execution_result'].get('stdout', '')}",
            source="supervisor_run",
        )
    return state


async def synthesizer_node(state: SupervisorState) -> SupervisorState:
    """Synthesizes a final human-readable output summary."""
    result = state["execution_result"]
    output = (
        f"✅ Task completed successfully.\n\n"
        f"Code:\n```python\n{state['code']}\n```\n\n"
        f"Output:\n{result.get('stdout', 'No output')}"
        if result.get("success")
        else f"⚠️ Task completed with issues.\nError: {result.get('stderr', 'Unknown')}"
    )
    return {**state, "final_output": output}


def should_continue(state: SupervisorState) -> Literal["coder", "synthesizer"]:
    """Router: if more plan steps remain, loop back to coder."""
    if state["current_step"] < len(state["plan"]) - 1:
        return "coder"
    return "synthesizer"


# ── Graph Builder ─────────────────────────────────────────────────────────────
def build_supervisor_graph():
    """Builds and compiles the LangGraph supervisor workflow."""
    if not LANGGRAPH_AVAILABLE:
        return None

    graph = StateGraph(SupervisorState)
    graph.add_node("memory_recall", memory_recall_node)
    graph.add_node("planner", planner_node)
    graph.add_node("coder", coder_node)
    graph.add_node("executor", executor_node)
    graph.add_node("memory_store", memory_store_node)
    graph.add_node("synthesizer", synthesizer_node)

    graph.set_entry_point("memory_recall")
    graph.add_edge("memory_recall", "planner")
    graph.add_edge("planner", "coder")
    graph.add_edge("coder", "executor")
    graph.add_edge("executor", "memory_store")
    graph.add_conditional_edges("memory_store", should_continue)
    graph.add_edge("synthesizer", END)

    return graph.compile()


# ── Fallback Supervisor (no LangGraph) ───────────────────────────────────────
async def run_supervisor_simple(goal: str, provider: str = "ollama") -> dict:
    """
    Linear supervisor pipeline — runs even without LangGraph installed.
    Executes: memory_recall → plan → code → execute → store → synthesize.
    """
    state: SupervisorState = {
        "goal": goal,
        "plan": [],
        "current_step": 0,
        "code": "",
        "execution_result": {},
        "memory_context": "",
        "final_output": "",
        "provider": provider,
        "errors": [],
    }

    state = await memory_recall_node(state)
    state = await planner_node(state)
    state = await coder_node(state)
    state = await executor_node(state)
    state = await memory_store_node(state)
    state = await synthesizer_node(state)

    return {
        "goal": goal,
        "plan": state["plan"],
        "final_output": state["final_output"],
        "execution_result": state["execution_result"],
        "memory_context_used": bool(state["memory_context"]),
        "langgraph": LANGGRAPH_AVAILABLE,
    }
