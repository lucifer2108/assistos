from dataclasses import dataclass
from typing import Any, Iterator

from assistai.memory import MemoryStore
from assistai.tools import ToolRegistry
from assistai.llm import ModelRouter

SYSTEM_PROMPT = (
    "You are ASSIST OS, a sovereign AI operating-system kernel. "
    "You govern subordinate tools and models on behalf of the user. "
    "Be direct, technically precise, and concise."
)


@dataclass
class AgentResult:
    output: str
    run_id: str
    model: str
    backend: str


class AgentLoop:
    def __init__(self, memory: MemoryStore, tools: ToolRegistry, router: ModelRouter | None = None):
        self.memory, self.tools, self.router = memory, tools, router

    def run(self, task: str, session_id: str = "default", model: str | None = None,
            history: list[dict[str, str]] | None = None) -> AgentResult:
        task = task.strip()
        if not task:
            raise ValueError("task must not be empty")

        persist = history is None   # explicit history = stateless call, don't touch shared memory
        if persist:
            self.memory.set("last_task", task)
            self.memory.append_turn(session_id, "user", task)

        if self.router is None:
            # No model backend configured -- degrade gracefully instead of crashing.
            output = f"AssistAI foundation received: {task}"
            if persist:
                self.memory.append_turn(session_id, "assistant", output)
            return AgentResult(output=output, run_id=session_id, model="none", backend="none")

        messages = [{"role": "system", "content": SYSTEM_PROMPT}]
        messages += history if history is not None else self.memory.get_history(session_id)

        result = self.router.chat(messages, model=model)
        if persist:
            self.memory.append_turn(session_id, "assistant", result.content)
        return AgentResult(output=result.content, run_id=session_id,
                            model=result.model, backend=result.backend)

    def run_stream(self, task: str, session_id: str = "default",
                   model: str | None = None,
                   history: list[dict[str, str]] | None = None) -> Iterator[str]:
        task = task.strip()
        if not task:
            raise ValueError("task must not be empty")
        persist = history is None
        if persist:
            self.memory.set("last_task", task)
            self.memory.append_turn(session_id, "user", task)

        if self.router is None:
            output = f"AssistAI foundation received: {task}"
            if persist:
                self.memory.append_turn(session_id, "assistant", output)
            yield output
            return

        messages = [{"role": "system", "content": SYSTEM_PROMPT}]
        messages += history if history is not None else self.memory.get_history(session_id)

        full = []
        for delta in self.router.stream_chat(messages, model=model):
            full.append(delta)
            yield delta
        if persist:
            self.memory.append_turn(session_id, "assistant", "".join(full))
