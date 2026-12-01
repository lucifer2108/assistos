"""ASSIST OS — Sprint A · Team Brain API Router"""
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from src.team_brain.brain import team_brain

router = APIRouter(prefix="/team-brain", tags=["Team Brain — Sprint A·A4"])


class LogInteractionRequest(BaseModel):
    agent_type: str
    task: str
    output: str
    agent_id: str = ""
    success: bool = True
    duration_s: float = 0.0
    provider_used: str = "ollama"
    session_id: str | None = None
    knowledge_docs: list[str] = []
    metadata: dict = {}


class RecordDecisionRequest(BaseModel):
    decision_type: str
    context: str
    decision_made: str
    reasoning_summary: str
    agent_id: str = ""
    alternatives: list[str] = []
    confidence: float = 0.0
    session_id: str | None = None
    metadata: dict = {}


class ReviseDecisionRequest(BaseModel):
    outcome: str
    outcome_notes: str = ""


@router.post("/interactions")
async def log_interaction(req: LogInteractionRequest):
    interaction = await team_brain.log_interaction(
        agent_type=req.agent_type, task=req.task, output=req.output,
        agent_id=req.agent_id, success=req.success, duration_s=req.duration_s,
        provider_used=req.provider_used, session_id=req.session_id,
        knowledge_docs=req.knowledge_docs, metadata=req.metadata,
    )
    return {"interaction_id": interaction.interaction_id, "logged": True}


@router.get("/interactions")
async def get_interactions(agent_type: str | None = None, success_only: bool = False, limit: int = 50):
    return {"interactions": team_brain.get_interactions(agent_type, success_only, limit)}


@router.post("/decisions")
async def record_decision(req: RecordDecisionRequest):
    decision = await team_brain.record_decision(
        decision_type=req.decision_type, context=req.context,
        decision_made=req.decision_made, reasoning_summary=req.reasoning_summary,
        agent_id=req.agent_id, alternatives=req.alternatives,
        confidence=req.confidence, session_id=req.session_id, metadata=req.metadata,
    )
    return {"decision_id": decision.decision_id, "recorded": True}


@router.get("/decisions")
async def get_decisions(decision_type: str | None = None, min_confidence: float = 0.0, limit: int = 50):
    return {"decisions": team_brain.get_decisions(decision_type, min_confidence, limit)}


@router.patch("/decisions/{decision_id}")
async def revise_decision(decision_id: str, req: ReviseDecisionRequest):
    decision = await team_brain.revise_decision(decision_id, req.outcome, req.outcome_notes)
    if not decision:
        raise HTTPException(status_code=404, detail="Decision not found")
    return {"decision_id": decision_id, "outcome": req.outcome, "revised": True}


@router.get("/agents/{agent_type}/summary")
async def agent_summary(agent_type: str):
    return team_brain.get_agent_summary(agent_type)


@router.get("/stats")
async def brain_stats():
    return team_brain.stats()
