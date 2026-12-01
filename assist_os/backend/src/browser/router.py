"""ASSIST OS — Sprint A · Browser OS API Router"""
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from src.browser.engine import registry, automation

router = APIRouter(prefix="/browser", tags=["Browser OS — Sprint A·A1"])


class CreateSessionRequest(BaseModel):
    agent_id: str
    metadata: dict = {}


class NavigateRequest(BaseModel):
    session_id: str
    url: str


class ScreenshotRequest(BaseModel):
    session_id: str
    output_path: str = "/tmp/assist_os_screenshot.png"


@router.post("/sessions")
async def create_session(req: CreateSessionRequest):
    """Creates a new governed browser session with Redis persistence."""
    session = await registry.create(req.agent_id, req.metadata)
    return {
        "session_id": session.session_id,
        "sandbox_id": session.sandbox_id,
        "agent_id": session.agent_id,
        "ttl": session.ttl,
        "created_at": session.created_at,
    }


@router.get("/sessions")
async def list_sessions():
    sessions = await registry.list_active()
    return {
        "sessions": [
            {
                "session_id": s.session_id,
                "agent_id": s.agent_id,
                "active_url": s.active_url,
                "playbook_state": s.playbook_state,
                "command_count": s.command_count,
                "last_activity": s.last_activity,
            }
            for s in sessions
        ],
        "count": len(sessions),
    }


@router.get("/sessions/{session_id}")
async def get_session(session_id: str):
    session = await registry.get(session_id)
    if not session:
        raise HTTPException(status_code=404, detail="Session not found")
    return {
        "session_id": session.session_id,
        "agent_id": session.agent_id,
        "active_url": session.active_url,
        "playbook_state": session.playbook_state,
        "command_count": session.command_count,
        "error_count": session.error_count,
        "created_at": session.created_at,
        "last_activity": session.last_activity,
        "is_expired": session.is_expired(),
    }


@router.delete("/sessions/{session_id}")
async def close_session(session_id: str):
    closed = await registry.close(session_id)
    if not closed:
        raise HTTPException(status_code=404, detail="Session not found")
    return {"closed": True, "session_id": session_id}


@router.post("/navigate")
async def navigate(req: NavigateRequest):
    """Navigate browser session to URL — passes through governance."""
    return await automation.navigate(req.session_id, req.url)


@router.post("/screenshot")
async def screenshot(req: ScreenshotRequest):
    return await automation.screenshot(req.session_id, req.output_path)


@router.get("/sessions/{session_id}/links")
async def extract_links(session_id: str):
    return await automation.extract_links(session_id)


@router.post("/cleanup")
async def cleanup_expired():
    """Remove all expired sessions from registry."""
    count = await registry.cleanup_expired()
    return {"cleaned_up": count}
