"""
ASSIST OS — Sprint A · Event Bus
Central async event system. Every subsystem publishes events here.
No direct coupling between subsystems — all communication through events.

Event types:
  Browser:     BrowserSessionCreated, BrowserCommandExecuted, BrowserSessionClosed
  Knowledge:   KnowledgeIngested, KnowledgeDeduplicated, KnowledgeClassified
  Governance:  PolicyViolationDetected, PermissionGranted, PermissionDenied
  Agent:       AgentTaskStarted, AgentTaskCompleted, AgentTaskFailed
  Decision:    DecisionRecorded, DecisionRevised
  System:      SystemHealthChanged, ModelSwitched, WorkflowStarted
"""
import asyncio
import time
import uuid
from dataclasses import dataclass, field, asdict
from typing import Any, Callable, Coroutine
from enum import StrEnum


# ── Event Types ───────────────────────────────────────────────────────────────
class EventType(StrEnum):
    # Browser OS
    BROWSER_SESSION_CREATED   = "browser.session.created"
    BROWSER_SESSION_CLOSED    = "browser.session.closed"
    BROWSER_COMMAND_EXECUTED  = "browser.command.executed"
    BROWSER_POLICY_BLOCKED    = "browser.policy.blocked"

    # Knowledge Engine
    KNOWLEDGE_EXTRACTED       = "knowledge.extracted"
    KNOWLEDGE_VALIDATED       = "knowledge.validated"
    KNOWLEDGE_DEDUPLICATED    = "knowledge.deduplicated"
    KNOWLEDGE_CLASSIFIED      = "knowledge.classified"
    KNOWLEDGE_INGESTED        = "knowledge.ingested"
    KNOWLEDGE_FAILED          = "knowledge.failed"

    # Governance
    POLICY_VIOLATION          = "governance.policy.violation"
    PERMISSION_GRANTED        = "governance.permission.granted"
    PERMISSION_DENIED         = "governance.permission.denied"
    RISK_EVALUATED            = "governance.risk.evaluated"

    # Agent / Team Brain
    AGENT_TASK_STARTED        = "agent.task.started"
    AGENT_TASK_COMPLETED      = "agent.task.completed"
    AGENT_TASK_FAILED         = "agent.task.failed"
    AGENT_INTERACTION_LOGGED  = "agent.interaction.logged"
    DECISION_RECORDED         = "decision.recorded"
    DECISION_REVISED          = "decision.revised"

    # System
    SYSTEM_HEALTH_CHANGED     = "system.health.changed"
    MODEL_SWITCHED            = "system.model.switched"
    WORKFLOW_STARTED          = "system.workflow.started"
    WORKFLOW_COMPLETED        = "system.workflow.completed"


# ── Event Model ───────────────────────────────────────────────────────────────
@dataclass
class Event:
    type: EventType
    payload: dict[str, Any] = field(default_factory=dict)
    event_id: str = field(default_factory=lambda: str(uuid.uuid4()))
    source: str = "system"
    session_id: str | None = None
    agent_id: str | None = None
    timestamp: float = field(default_factory=time.time)
    correlation_id: str | None = None   # links related events

    def to_dict(self) -> dict:
        d = asdict(self)
        d["type"] = str(self.type)
        return d

    @classmethod
    def create(
        cls,
        event_type: EventType,
        payload: dict,
        source: str = "system",
        session_id: str | None = None,
        agent_id: str | None = None,
        correlation_id: str | None = None,
    ) -> "Event":
        return cls(
            type=event_type,
            payload=payload,
            source=source,
            session_id=session_id,
            agent_id=agent_id,
            correlation_id=correlation_id,
        )


# ── Event Bus ─────────────────────────────────────────────────────────────────
Handler = Callable[[Event], Coroutine]


class EventBus:
    """
    In-process async event bus with Redis persistence (optional).
    Subsystems subscribe to event types; events are dispatched to all handlers.
    Maintains an in-memory event log for audit and replay.
    """

    def __init__(self, max_log_size: int = 10_000):
        self._handlers: dict[str, list[Handler]] = {}
        self._wildcard_handlers: list[Handler] = []
        self._log: list[Event] = []
        self._max_log = max_log_size
        self._redis = None
        self._stats = {"published": 0, "delivered": 0, "errors": 0}

    # ── Redis integration (optional) ──────────────────────────────────────────
    async def connect_redis(self, redis_url: str = "redis://localhost:6379"):
        try:
            import redis.asyncio as aioredis
            client = aioredis.from_url(redis_url, decode_responses=True)
            await client.ping()           # fail fast so we really do run without Redis when it's down
            self._redis = client
        except Exception:
            pass  # Run without Redis if unavailable

    # ── Subscription ──────────────────────────────────────────────────────────
    def subscribe(self, event_type: EventType, handler: Handler):
        """Subscribe a coroutine handler to a specific event type."""
        key = str(event_type)
        if key not in self._handlers:
            self._handlers[key] = []
        self._handlers[key].append(handler)

    def subscribe_all(self, handler: Handler):
        """Subscribe to ALL events (wildcard — use for logging/telemetry)."""
        self._wildcard_handlers.append(handler)

    def unsubscribe(self, event_type: EventType, handler: Handler):
        key = str(event_type)
        if key in self._handlers:
            self._handlers[key] = [h for h in self._handlers[key] if h != handler]

    # ── Publishing ────────────────────────────────────────────────────────────
    async def publish(self, event: Event) -> int:
        """
        Publishes an event to all subscribers.
        Returns the number of handlers that processed it.
        Persists to Redis stream if connected.
        """
        self._stats["published"] += 1
        self._log_event(event)

        # Persist to Redis stream
        if self._redis:
            try:
                await self._redis.xadd(
                    f"assist:events:{event.type}",
                    event.to_dict(),
                    maxlen=5_000,
                )
            except Exception:
                pass

        # Dispatch to type-specific handlers
        handlers = self._handlers.get(str(event.type), [])
        all_handlers = handlers + self._wildcard_handlers
        dispatched = 0

        for handler in all_handlers:
            try:
                await handler(event)
                dispatched += 1
                self._stats["delivered"] += 1
            except Exception as e:
                self._stats["errors"] += 1
                # Don't let one bad handler block others

        return dispatched

    async def emit(
        self,
        event_type: EventType,
        payload: dict,
        source: str = "system",
        **kwargs,
    ) -> int:
        """Convenience shortcut: create and publish in one call."""
        event = Event.create(event_type, payload, source=source, **kwargs)
        return await self.publish(event)

    # ── Log & Replay ──────────────────────────────────────────────────────────
    def _log_event(self, event: Event):
        self._log.append(event)
        if len(self._log) > self._max_log:
            self._log = self._log[-self._max_log:]

    def get_log(
        self,
        event_type: EventType | None = None,
        source: str | None = None,
        limit: int = 100,
    ) -> list[dict]:
        events = self._log
        if event_type:
            events = [e for e in events if e.type == event_type]
        if source:
            events = [e for e in events if e.source == source]
        return [e.to_dict() for e in events[-limit:]]

    def stats(self) -> dict:
        return {
            **self._stats,
            "log_size": len(self._log),
            "subscriptions": {k: len(v) for k, v in self._handlers.items()},
            "wildcard_handlers": len(self._wildcard_handlers),
            "redis_connected": self._redis is not None,
        }


# ── Global Event Bus singleton ────────────────────────────────────────────────
bus = EventBus()


# ── Helper decorators ─────────────────────────────────────────────────────────
def on_event(event_type: EventType):
    """Decorator to register an async function as an event handler."""
    def decorator(fn: Handler):
        bus.subscribe(event_type, fn)
        return fn
    return decorator
