"""ASSIST OS — Sprint A · Event Bus API Router"""
from fastapi import APIRouter
from pydantic import BaseModel
from src.event_bus.bus import bus, EventType, Event

router = APIRouter(prefix="/events", tags=["Event Bus — Sprint A"])


class EmitRequest(BaseModel):
    event_type: str
    payload: dict = {}
    source: str = "api"
    session_id: str | None = None
    agent_id: str | None = None


@router.post("/emit")
async def emit_event(req: EmitRequest):
    """Manually emit an event to the bus (testing/admin use)."""
    try:
        event_type = EventType(req.event_type)
    except ValueError:
        return {"error": f"Unknown event type: {req.event_type}", "valid": [str(e) for e in EventType]}
    dispatched = await bus.emit(
        event_type, req.payload, source=req.source,
        session_id=req.session_id, agent_id=req.agent_id,
    )
    return {"emitted": True, "event_type": req.event_type, "handlers_notified": dispatched}


@router.get("/log")
async def get_event_log(
    event_type: str | None = None,
    source: str | None = None,
    limit: int = 100,
):
    """Returns recent events from the in-memory event log."""
    etype = EventType(event_type) if event_type else None
    return {"events": bus.get_log(etype, source, limit)}


@router.get("/stats")
async def event_stats():
    return {"stats": bus.stats()}


@router.get("/types")
async def list_event_types():
    return {"event_types": [str(e) for e in EventType]}
