from fastapi import APIRouter, HTTPException, Request, Header
from pydantic import BaseModel
from typing import Any, Optional

from app.services import kernel, ryaag
from app.security.paths import safe_join
from app.core.config import settings
from app.agents import runtime
from app.tools.registry import registry
from app.workers.queue import default_queue
from app.automation.alert_receiver import verify_hmac_signature, handle_prometheus_webhook
from app.automation.graphs import AUTOMATION_METRICS
from app.policy.audit import POLICY_AUDIT_LOG

router = APIRouter()

# --- Layer 0 Kernel Pipeline ---
class KernelStep(BaseModel):
    stage: str
    current: Optional[str] = None
    payload: dict[str, Any] = {}

@router.post("/api/v1/kernel/step")
def kernel_step(body: KernelStep):
    try:
        requested = kernel.Stage(body.stage)
        current = kernel.Stage(body.current) if body.current else None
        kernel.validate_transition(current, requested)
    except ValueError as e:
        raise HTTPException(400, str(e))
    return kernel.summarize(requested, body.payload)

class KernelRunBody(BaseModel):
    goal: str
    background: bool = False

@router.post("/api/v1/kernel/run")
def kernel_run(body: KernelRunBody):
    if body.background:
        job = default_queue.enqueue("agent_goal", {"goal": body.goal})
        from fastapi.responses import JSONResponse
        return JSONResponse(status_code=202, content={"session_id": job["job_id"], "status": "queued"})
    state = runtime.start(body.goal)
    return state

# --- RYAAG Endpoints (tagged `openwebui` for Open WebUI Tool Server discovery) ---
class IngestBody(BaseModel):
    doc_id: str
    text: str
    metadata: dict[str, Any] = {}

@router.post("/api/v1/ryaag/ingest", tags=["openwebui"])
def ryaag_ingest(body: IngestBody):
    return ryaag.ingest(body.doc_id, body.text, body.metadata)

class QueryBody(BaseModel):
    query: str
    top_k: int = 5

@router.post("/api/v1/ryaag/query", tags=["openwebui"])
def ryaag_query(body: QueryBody):
    return {"results": ryaag.query(body.query, body.top_k)}

@router.get("/api/v1/storage/resolve")
def resolve(path: str):
    try:
        return {"resolved": safe_join(settings.STORAGE_ROOT, path)}
    except ValueError as e:
        raise HTTPException(400, str(e))

# --- Phase 3: Agent Sessions & Graph Inspection ---
@router.get("/api/v1/sessions/{session_id}/graph")
def session_graph(session_id: str):
    try:
        return runtime.get_status(session_id)
    except KeyError as e:
        raise HTTPException(404, str(e))

class GateResolveBody(BaseModel):
    response: str
    reason: str = ""

@router.post("/api/v1/gates/{session_id}/resolve")
def resolve_human_gate(session_id: str, body: GateResolveBody):
    try:
        return runtime.resolve_gate(session_id, body.response, body.reason)
    except KeyError as e:
        raise HTTPException(404, str(e))
    except ValueError as e:
        raise HTTPException(409, str(e))

# --- Phase 4: Tool Registry ---
@router.get("/api/v1/tools", tags=["openwebui"])
def get_tools():
    return {"tools": registry.list_tools()}

class ToolInvokeBody(BaseModel):
    args: dict[str, Any] = {}
    session_id: str = "-"
    approved: bool = False

@router.post("/api/v1/tools/{tool_name}/invoke")
def invoke_tool(tool_name: str, body: ToolInvokeBody):
    try:
        res = registry.invoke(tool_name, body.args, session_id=body.session_id, approved=body.approved)
        return {"tool": tool_name, "result": res}
    except (KeyError, FileNotFoundError) as e:
        raise HTTPException(404, str(e))
    except (PermissionError, ValueError, TimeoutError) as e:
        raise HTTPException(400, str(e))

# --- Phase 5: Queue & Workers ---
@router.get("/api/v1/workers/queue")
def queue_status():
    return default_queue.stats()

# --- Phase 6: Self-Healing Alert Receiver ---
@router.post("/api/v1/alerts/prometheus")
async def prometheus_alerts(
    request: Request,
    x_alertmanager_signature: Optional[str] = Header(default=None),
):
    raw_body = await request.body()
    if not x_alertmanager_signature or not verify_hmac_signature(raw_body, x_alertmanager_signature):
        raise HTTPException(401, "Invalid or missing HMAC signature")
    payload = await request.json()
    return handle_prometheus_webhook(payload)

@router.get("/api/v1/automation/metrics")
def automation_metrics():
    return AUTOMATION_METRICS

# --- Phase 8: Policy Audit ---
@router.get("/api/v1/policy/audit")
def policy_audit():
    return {"decisions": POLICY_AUDIT_LOG}

# --- Admin Endpoint (Explicitly excluded from Open WebUI Tool Spec) ---
@router.post("/api/v1/admin/rotate-keys", tags=["admin"])
def rotate_admin_keys():
    return {"rotated": True}
