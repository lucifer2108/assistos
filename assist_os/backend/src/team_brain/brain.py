"""
ASSIST OS — Sprint A · Team Brain (A4)
Permanent organizational memory for agent interactions and decisions.

Design per blueprint review:
  - reasoning_summary: str  (not reasoning_trace: dict)
  - metadata: dict          (confidence, candidates, evidence)

Every major operation writes:
  AgentInteraction + DecisionRecord → creates permanent org memory

Event flows:
  Research Agent → Knowledge Pipeline → Decision Record Created
  Dev Agent → Code Execution → Decision Record Created
  Browser Agent → Navigation → Decision Record Created
"""
import time
import uuid
from dataclasses import dataclass, field, asdict
from typing import Any


# ════════════════════════════════════════════════════════════════════════════════
#  DATA MODELS
# ════════════════════════════════════════════════════════════════════════════════
@dataclass
class AgentInteraction:
    """Records every significant agent operation."""
    interaction_id: str = field(default_factory=lambda: str(uuid.uuid4()))
    agent_id: str = ""
    agent_type: str = ""                  # planner, researcher, dev, reviewer, security…
    session_id: str | None = None
    task: str = ""
    input_summary: str = ""              # First 500 chars of input
    output_summary: str = ""             # First 500 chars of output
    success: bool = True
    duration_s: float = 0.0
    provider_used: str = "ollama"        # Which LLM was used
    tokens_estimated: int = 0
    knowledge_docs_referenced: list[str] = field(default_factory=list)
    timestamp: float = field(default_factory=time.time)
    metadata: dict = field(default_factory=dict)

    def to_dict(self) -> dict:
        return asdict(self)


@dataclass
class DecisionRecord:
    """
    Records important system decisions with reasoning summary (not full trace).
    Design: reasoning_summary: str + metadata: dict (not reasoning_trace: dict)

    Example:
      reasoning_summary = "Selected DeepSeek R1 due to lower cost and adequate reasoning score."
      metadata = {
          "confidence": 0.91,
          "candidate_models": ["gpt-4o", "claude", "deepseek-r1"],
          "benchmark_snapshot": "deepseek scored 87.2 on MMLU",
          "cost_per_1k_tokens": {"gpt-4o": 0.005, "deepseek-r1": 0.00014},
      }
    """
    decision_id: str = field(default_factory=lambda: str(uuid.uuid4()))
    decision_type: str = ""              # model_selection, route_assignment, policy_enforcement…
    agent_id: str = ""
    session_id: str | None = None
    context: str = ""                    # What situation triggered this decision
    decision_made: str = ""             # The actual decision / outcome
    reasoning_summary: str = ""          # Human-readable summary of WHY (not full trace)
    alternatives_considered: list[str] = field(default_factory=list)
    confidence: float = 0.0             # 0.0 – 1.0
    outcome: str = "pending"            # pending / success / failure / revised
    outcome_notes: str = ""
    timestamp: float = field(default_factory=time.time)
    revised_at: float | None = None
    metadata: dict = field(default_factory=dict)  # Structured evidence, benchmarks, scores

    def to_dict(self) -> dict:
        return asdict(self)


# ════════════════════════════════════════════════════════════════════════════════
#  TEAM BRAIN STORE
# ════════════════════════════════════════════════════════════════════════════════
class TeamBrain:
    """
    In-memory + persisted store for agent interactions and decisions.
    Publishes events to the bus on every write.
    Integrates with Neo4j graph for relationship mapping.
    """

    def __init__(self, max_interactions: int = 10_000, max_decisions: int = 5_000):
        self._interactions: list[AgentInteraction] = []
        self._decisions: dict[str, DecisionRecord] = {}
        self._max_i = max_interactions
        self._max_d = max_decisions

    # ── Agent Interactions ────────────────────────────────────────────────────
    async def log_interaction(
        self,
        agent_type: str,
        task: str,
        output: str,
        agent_id: str = "",
        success: bool = True,
        duration_s: float = 0.0,
        provider_used: str = "ollama",
        session_id: str | None = None,
        knowledge_docs: list[str] | None = None,
        metadata: dict | None = None,
    ) -> AgentInteraction:
        interaction = AgentInteraction(
            agent_id=agent_id or f"{agent_type}_{str(uuid.uuid4())[:8]}",
            agent_type=agent_type,
            session_id=session_id,
            task=task[:500],
            input_summary=task[:500],
            output_summary=output[:500],
            success=success,
            duration_s=duration_s,
            provider_used=provider_used,
            knowledge_docs_referenced=knowledge_docs or [],
            metadata=metadata or {},
        )

        self._interactions.append(interaction)
        if len(self._interactions) > self._max_i:
            self._interactions = self._interactions[-self._max_i:]

        # Persist to graph memory
        await self._graph_record_interaction(interaction)

        # Publish event
        await self._emit_interaction(interaction)

        return interaction

    # ── Decision Records ──────────────────────────────────────────────────────
    async def record_decision(
        self,
        decision_type: str,
        context: str,
        decision_made: str,
        reasoning_summary: str,
        agent_id: str = "",
        alternatives: list[str] | None = None,
        confidence: float = 0.0,
        session_id: str | None = None,
        metadata: dict | None = None,
    ) -> DecisionRecord:
        """
        Records an important system decision.

        Args:
            reasoning_summary: Human-readable WHY (e.g. "Selected Groq due to latency SLA")
            metadata: Structured evidence {"confidence": 0.91, "candidates": [...]}
        """
        decision = DecisionRecord(
            decision_type=decision_type,
            agent_id=agent_id or "system",
            session_id=session_id,
            context=context[:500],
            decision_made=decision_made[:500],
            reasoning_summary=reasoning_summary[:1000],
            alternatives_considered=alternatives or [],
            confidence=confidence,
            metadata=metadata or {},
        )

        self._decisions[decision.decision_id] = decision
        if len(self._decisions) > self._max_d:
            # Remove oldest
            oldest = sorted(self._decisions.values(), key=lambda d: d.timestamp)
            for old in oldest[:100]:
                del self._decisions[old.decision_id]

        await self._graph_record_decision(decision)
        await self._emit_decision(decision)

        return decision

    async def revise_decision(
        self,
        decision_id: str,
        outcome: str,
        outcome_notes: str = "",
    ) -> DecisionRecord | None:
        decision = self._decisions.get(decision_id)
        if not decision:
            return None
        decision.outcome = outcome
        decision.outcome_notes = outcome_notes
        decision.revised_at = time.time()
        await self._emit_revision(decision)
        return decision

    # ── Queries ───────────────────────────────────────────────────────────────
    def get_interactions(
        self,
        agent_type: str | None = None,
        success_only: bool = False,
        limit: int = 50,
    ) -> list[dict]:
        results = self._interactions
        if agent_type:
            results = [i for i in results if i.agent_type == agent_type]
        if success_only:
            results = [i for i in results if i.success]
        return [i.to_dict() for i in results[-limit:]]

    def get_decisions(
        self,
        decision_type: str | None = None,
        min_confidence: float = 0.0,
        limit: int = 50,
    ) -> list[dict]:
        results = list(self._decisions.values())
        if decision_type:
            results = [d for d in results if d.decision_type == decision_type]
        if min_confidence > 0:
            results = [d for d in results if d.confidence >= min_confidence]
        results.sort(key=lambda d: d.timestamp, reverse=True)
        return [d.to_dict() for d in results[:limit]]

    def get_agent_summary(self, agent_type: str) -> dict:
        interactions = [i for i in self._interactions if i.agent_type == agent_type]
        if not interactions:
            return {"agent_type": agent_type, "interactions": 0}
        successes = sum(1 for i in interactions if i.success)
        return {
            "agent_type": agent_type,
            "interactions": len(interactions),
            "success_rate": round(successes / len(interactions), 2),
            "avg_duration_s": round(
                sum(i.duration_s for i in interactions) / len(interactions), 2
            ),
            "providers_used": list({i.provider_used for i in interactions}),
            "last_active": max(i.timestamp for i in interactions),
        }

    def stats(self) -> dict:
        return {
            "total_interactions": len(self._interactions),
            "total_decisions": len(self._decisions),
            "agent_types": list({i.agent_type for i in self._interactions}),
            "decision_types": list({d.decision_type for d in self._decisions.values()}),
            "success_rate": (
                round(sum(1 for i in self._interactions if i.success) / len(self._interactions), 2)
                if self._interactions else 0.0
            ),
        }

    # ── Graph Integration ─────────────────────────────────────────────────────
    async def _graph_record_interaction(self, interaction: AgentInteraction):
        try:
            from src.memory.graph.store import graph_memory
            agent_gid = graph_memory.add_entity(
                "Agent",
                entity_id=interaction.agent_id,
                type=interaction.agent_type,
                name=interaction.agent_type,
            )
            task_gid = graph_memory.add_entity(
                "Task",
                goal=interaction.task,
                success=interaction.success,
                provider=interaction.provider_used,
                timestamp=interaction.timestamp,
            )
            graph_memory.add_relationship(agent_gid, task_gid, "EXECUTED",
                                          duration=interaction.duration_s)
        except Exception:
            pass

    async def _graph_record_decision(self, decision: DecisionRecord):
        try:
            from src.memory.graph.store import graph_memory
            graph_memory.add_entity(
                "Decision",
                entity_id=decision.decision_id,
                decision_type=decision.decision_type,
                decision_made=decision.decision_made,
                reasoning=decision.reasoning_summary[:200],
                confidence=decision.confidence,
                timestamp=decision.timestamp,
            )
        except Exception:
            pass

    # ── Event Publishing ──────────────────────────────────────────────────────
    async def _emit_interaction(self, interaction: AgentInteraction):
        try:
            from src.event_bus.bus import bus, EventType
            await bus.emit(EventType.AGENT_INTERACTION_LOGGED, {
                "interaction_id": interaction.interaction_id,
                "agent_type": interaction.agent_type,
                "task": interaction.task[:100],
                "success": interaction.success,
                "duration_s": interaction.duration_s,
            }, source="team_brain", agent_id=interaction.agent_id)
        except Exception:
            pass

    async def _emit_decision(self, decision: DecisionRecord):
        try:
            from src.event_bus.bus import bus, EventType
            await bus.emit(EventType.DECISION_RECORDED, {
                "decision_id": decision.decision_id,
                "decision_type": decision.decision_type,
                "decision_made": decision.decision_made[:100],
                "confidence": decision.confidence,
            }, source="team_brain", agent_id=decision.agent_id)
        except Exception:
            pass

    async def _emit_revision(self, decision: DecisionRecord):
        try:
            from src.event_bus.bus import bus, EventType
            await bus.emit(EventType.DECISION_REVISED, {
                "decision_id": decision.decision_id,
                "outcome": decision.outcome,
                "outcome_notes": decision.outcome_notes,
            }, source="team_brain")
        except Exception:
            pass


# Singleton
team_brain = TeamBrain()
