"""
ASSIST OS — AI Kernel: Agent Scheduler (v4.0 — Stream A)
The kernel is the foundation everything else depends on.
Manages task queues, agent lifecycle, memory allocation, and the event bus.

Core Kernel API:
  CreateTask()    → enqueue a goal with priority
  SpawnAgent()    → instantiate an agent for a task
  AllocateMemory() → assign a ChromaDB collection scope
  RouteModel()    → select the best LLM for a task type
  ExecuteTool()   → run a sandboxed tool call
  StoreKnowledge() → persist results to vector + episodic memory
"""
import asyncio
import uuid
import time
from dataclasses import dataclass, field
from enum import StrEnum
from typing import Any, Callable, Coroutine
from collections import defaultdict


class TaskPriority(StrEnum):
    CRITICAL = "critical"
    HIGH = "high"
    NORMAL = "normal"
    LOW = "low"


class TaskStatus(StrEnum):
    QUEUED = "queued"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


@dataclass
class KernelTask:
    id: str = field(default_factory=lambda: str(uuid.uuid4()))
    goal: str = ""
    agent_type: str = "planner"
    priority: TaskPriority = TaskPriority.NORMAL
    status: TaskStatus = TaskStatus.QUEUED
    created_at: float = field(default_factory=time.time)
    started_at: float | None = None
    completed_at: float | None = None
    result: dict | None = None
    error: str | None = None
    metadata: dict = field(default_factory=dict)


class EventBus:
    """Lightweight async pub/sub event bus for inter-agent communication."""
    def __init__(self):
        self._subscribers: dict[str, list[Callable]] = defaultdict(list)

    def subscribe(self, event: str, handler: Callable):
        self._subscribers[event].append(handler)

    async def publish(self, event: str, payload: Any = None):
        for handler in self._subscribers.get(event, []):
            if asyncio.iscoroutinefunction(handler):
                await handler(payload)
            else:
                handler(payload)

    def unsubscribe(self, event: str, handler: Callable):
        self._subscribers[event] = [h for h in self._subscribers[event] if h != handler]


class AgentKernel:
    """
    The ASSIST OS AI Kernel.
    All modules — agents, memory, workflows — register and communicate through this.
    """
    def __init__(self):
        self._tasks: dict[str, KernelTask] = {}
        self._queue: asyncio.Queue = asyncio.Queue()
        self.event_bus = EventBus()
        self._running = False

    # ── Core Kernel API ───────────────────────────────────────────────────────

    def create_task(
        self,
        goal: str,
        agent_type: str = "planner",
        priority: TaskPriority = TaskPriority.NORMAL,
        metadata: dict | None = None,
    ) -> KernelTask:
        """Enqueue a new goal for agent execution."""
        task = KernelTask(
            goal=goal,
            agent_type=agent_type,
            priority=priority,
            metadata=metadata or {},
        )
        self._tasks[task.id] = task
        return task

    def allocate_memory(self, task_id: str) -> str:
        """Returns an isolated ChromaDB collection name scoped to this task."""
        return f"task_{task_id[:8]}"

    def route_model(self, task_type: str) -> str:
        """
        Stream D intelligent routing:
          research    → gemini   (large context window)
          coding      → groq     (fast, Claude-class quality)
          reasoning   → github   (GPT-4o free)
          fast_tasks  → groq     (14,400 req/day free)
          private     → ollama   (local, never leaves device)
          verify      → auto     (multi-agent consensus)
        """
        routing_map = {
            "research": "gemini",
            "coding": "groq",
            "reasoning": "github",
            "fast_tasks": "groq",
            "private": "ollama",
            "verify": "auto",
            "planning": "groq",
            "summarization": "gemini",
        }
        return routing_map.get(task_type, "auto")

    async def execute_tool(self, tool_name: str, params: dict) -> dict:
        """Routes a tool call through the appropriate execution adapter."""
        await self.event_bus.publish("tool.called", {"tool": tool_name, "params": params})
        return {"tool": tool_name, "params": params, "status": "dispatched"}

    async def store_knowledge(self, task_id: str, content: str, metadata: dict | None = None) -> dict:
        """Persists task outcomes into the Smart Memory Engine."""
        from src.memory.memory_manager import MemoryManager
        collection = self.allocate_memory(task_id)
        mm = MemoryManager(collection=collection)
        result = await mm.store(content, metadata={"task_id": task_id, **(metadata or {})})
        await self.event_bus.publish("knowledge.stored", {"task_id": task_id, "collection": collection})
        return result

    # ── Task lifecycle ────────────────────────────────────────────────────────

    def get_task(self, task_id: str) -> KernelTask | None:
        return self._tasks.get(task_id)

    def list_tasks(self, status: TaskStatus | None = None) -> list[dict]:
        tasks = list(self._tasks.values())
        if status:
            tasks = [t for t in tasks if t.status == status]
        return [
            {
                "id": t.id, "goal": t.goal[:80], "agent_type": t.agent_type,
                "priority": t.priority, "status": t.status,
                "created_at": t.created_at,
            }
            for t in sorted(tasks, key=lambda x: x.created_at, reverse=True)
        ]

    def kernel_status(self) -> dict:
        total = len(self._tasks)
        by_status = defaultdict(int)
        for t in self._tasks.values():
            by_status[t.status] += 1
        return {
            "total_tasks": total,
            "queued": by_status[TaskStatus.QUEUED],
            "running": by_status[TaskStatus.RUNNING],
            "completed": by_status[TaskStatus.COMPLETED],
            "failed": by_status[TaskStatus.FAILED],
            "event_bus_channels": len(kernel.event_bus._subscribers),
        }


# ── Singleton kernel instance ─────────────────────────────────────────────────
kernel = AgentKernel()
