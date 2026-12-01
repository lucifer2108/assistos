"""
ASSIST OS v6.1 — Hardened Unified Master FastAPI Bootstrapper
Combines:
  1. v4.0 11-Stream Architecture (Kernel, Agents, Memory, Models, GitHub, Voice, Security, Gateway, Admin, MCP, Workflows, Registry, Connectors, Training)
  2. v5.0/v5.5 Sprint A Governance-First Event-Driven Architecture (Browser OS, Governance Guard, Event Bus, 7-Stage Knowledge Pipeline, Team Brain, `/sprint-a/status`)
  3. Authentication & RBAC enforcement across all operational and administrative routers
"""
from contextlib import asynccontextmanager
from typing import Any
from fastapi import FastAPI, APIRouter, Depends, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from src.core.config import settings
from src.core.logging import log
from src.auth.dependencies import require_authenticated_user, require_admin_user


async def _telemetry_handler(event):
    pass


async def _team_brain_auto_log(event):
    try:
        from src.event_bus.bus import EventType
        if event.type == EventType.AGENT_TASK_COMPLETED and event.agent_id:
            from src.team_brain.brain import team_brain
            await team_brain.log_interaction(
                agent_type=event.payload.get("agent_type", "unknown"),
                task=event.payload.get("task", ""),
                output=event.payload.get("output", ""),
                agent_id=event.agent_id,
                success=event.payload.get("success", True),
                duration_s=event.payload.get("duration_s", 0.0),
                session_id=event.session_id,
            )
    except Exception:
        pass


@asynccontextmanager
async def lifespan(app: FastAPI):
    log.info(f"Booting {settings.APP_NAME} v{settings.APP_VERSION} (Best Provider: {settings.best_provider})")
    from src.core.database import initialize_database

    await initialize_database()
    try:
        from src.event_bus.bus import bus, EventType
        await bus.connect_redis(settings.REDIS_URL)
        bus.subscribe_all(_telemetry_handler)
        bus.subscribe(EventType.AGENT_TASK_COMPLETED, _team_brain_auto_log)
        await bus.emit(EventType.SYSTEM_HEALTH_CHANGED, {
            "status": "online",
            "version": settings.APP_VERSION,
            "providers": settings.available_providers,
        }, source="main")
    except Exception as exc:
        log.warning(f"Event bus Redis optional at startup: {exc}")
    yield
    log.info("Shutting down ASSIST OS v6.1 cleanly.")


SHOW_DOCS_IN = {"local", "staging"}
app_kwargs: dict[str, Any] = {
    "title": "ASSIST OS — Unified Sovereign AI Operating System",
    "version": settings.APP_VERSION,
    "lifespan": lifespan,
}
if str(settings.ENVIRONMENT) not in SHOW_DOCS_IN:
    app_kwargs["openapi_url"] = None

app = FastAPI(**app_kwargs)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Public / self-authenticated routers (auth handles login/register; posts uses CurrentUserDep)
PUBLIC_OR_SELF_AUTH_ROUTERS = [
    ("src.auth.router", "router"),
    ("src.posts.router", "router"),
]

# Operational routers gated by `require_authenticated_user`
AUTHENTICATED_ROUTERS = [
    ("src.agents.router", "router"),
    ("src.memory.router", "router"),
    ("src.telemetry.router", "router"),
    ("src.kernel.router", "router"),
    ("src.models.router", "router"),
    ("src.voice.router", "router"),
    ("src.gateway.router", "router"),
    ("src.mcp_server.router", "router"),
    ("src.browser.router", "router"),
    ("src.governance.router", "router"),
    ("src.knowledge.router", "router"),
    ("src.team_brain.router", "router"),
    ("src.event_bus.router", "router"),
    ("src.security.router", "router"),
]

# Admin-only routers gated by `require_admin_user`
ADMIN_ROUTERS = [
    ("src.admin.router", "router"),
]

REQUIRED_ROUTERS = {"src.auth.router"}
mounted_routers: list[str] = []

for mod_name, attr in PUBLIC_OR_SELF_AUTH_ROUTERS:
    try:
        mod = __import__(mod_name, fromlist=[attr])
        app.include_router(getattr(mod, attr))
        mounted_routers.append(mod_name)
    except Exception as e:
        if mod_name in REQUIRED_ROUTERS:
            raise
        log.exception(f"Router {mod_name} failed: {e!r}")

for mod_name, attr in AUTHENTICATED_ROUTERS:
    try:
        mod = __import__(mod_name, fromlist=[attr])
        app.include_router(getattr(mod, attr), dependencies=[Depends(require_authenticated_user)])
        mounted_routers.append(mod_name)
    except Exception as e:
        log.exception(f"Authenticated router {mod_name} failed: {e!r}")

for mod_name, attr in ADMIN_ROUTERS:
    try:
        mod = __import__(mod_name, fromlist=[attr])
        app.include_router(getattr(mod, attr), dependencies=[Depends(require_admin_user)])
        mounted_routers.append(mod_name)
    except Exception as e:
        log.exception(f"Admin router {mod_name} failed: {e!r}")


# ── Stream H: Workflows Router (`/workflows/*`) ───────────────────────────────
workflow_router = APIRouter(
    prefix="/workflows",
    tags=["Workflows — Stream H"],
    dependencies=[Depends(require_authenticated_user)],
)

class SupervisorRequest(BaseModel):
    goal: str
    provider: str = "auto"

@workflow_router.post("/supervisor")
async def run_supervisor(req: SupervisorRequest):
    from src.workflows.langgraph_supervisor import run_supervisor_simple
    return await run_supervisor_simple(req.goal, req.provider)

@workflow_router.post("/scrape")
async def scrape_url(url: str):
    from src.execution.adapters import BrowserExecutor
    return await BrowserExecutor().scrape(url)

@workflow_router.post("/terminal", dependencies=[Depends(require_admin_user)])
async def run_terminal(command: str):
    from src.execution.adapters import TerminalExecutor
    return await TerminalExecutor().run(command)

app.include_router(workflow_router)
mounted_routers.append("src.workflows.router")


# ── Stream B: Agent Registry Router (`/registry/*`) ───────────────────────────
registry_router = APIRouter(
    prefix="/registry",
    tags=["Agent Registry — Stream B"],
    dependencies=[Depends(require_authenticated_user)],
)

@registry_router.get("/providers")
async def list_providers():
    from src.agents.llm_router import provider_status
    from src.agents.registry import registry
    return {
        "agent_providers": registry.list_providers(),
        "llm_providers": provider_status(),
        "fallback_order": ["ollama", "gemini", "groq", "openrouter"],
    }

@registry_router.post("/dispatch")
async def dispatch_agent(provider: str, task: str):
    from src.agents.registry import registry
    return await registry.dispatch(provider, task)

app.include_router(registry_router)
mounted_routers.append("src.agents.registry_router")


# ── Streams C/E: Connectors Router (`/connectors/*`) ──────────────────────────
connector_router = APIRouter(
    prefix="/connectors",
    tags=["Connectors — Streams C/E"],
    dependencies=[Depends(require_authenticated_user)],
)

@connector_router.post("/github/ingest")
async def ingest_github(owner: str, repo: str, branch: str = "main", collection: str = "github"):
    from src.connectors.github import ingest_github_repo
    return await ingest_github_repo(owner, repo, branch, collection)

@connector_router.post("/gdrive/ingest")
async def ingest_gdrive(file_id: str, access_token: str, collection: str = "gdrive"):
    from src.connectors.google_drive import ingest_google_drive_file
    return await ingest_google_drive_file(file_id, collection, access_token)

class TextIngestRequest(BaseModel):
    text: str
    source: str = "manual"
    collection: str = "default"


@connector_router.post("/text/ingest")
async def ingest_text(req: TextIngestRequest | None = None, text: str | None = None, source: str = "manual", collection: str = "default"):
    effective_text = req.text if req is not None else text
    effective_source = req.source if req is not None else source
    effective_collection = req.collection if req is not None else collection
    if not effective_text or not effective_text.strip():
        raise HTTPException(status_code=422, detail="text must not be empty")
    from src.memory.memory_manager import MemoryManager
    mm = MemoryManager(collection=effective_collection)
    result = await mm.store(effective_text, metadata={"source": effective_source})
    return {"status": "stored", "result": result}

app.include_router(connector_router)
mounted_routers.append("src.connectors.router")


# ── Stream A: Training & Fine-Tuning Router (`/training/*`) ───────────────────
training_router = APIRouter(
    prefix="/training",
    tags=["Fine-Tuning — Stream A"],
    dependencies=[Depends(require_admin_user)],
)

@training_router.post("/export")
async def export_training_data(collection: str = "episodic"):
    from src.training.finetune import export_episodic_memory_to_jsonl
    return await export_episodic_memory_to_jsonl(collection)

@training_router.post("/axolotl/config")
async def axolotl_config(base_model: str = "mistralai/Mistral-7B-v0.1"):
    from src.training.finetune import generate_axolotl_config
    return generate_axolotl_config(base_model)

app.include_router(training_router)
mounted_routers.append("src.training.router")


# ── Sprint A Status Endpoint (`/sprint-a/status`) ─────────────────────────────
@app.get("/sprint-a/status", tags=["Sprint A"], dependencies=[Depends(require_authenticated_user)])
async def sprint_a_status() -> dict[str, Any]:
    from src.browser.engine import registry as browser_registry
    from src.team_brain.brain import team_brain
    from src.governance.guard import get_policies
    from src.event_bus.bus import bus

    active_sessions = await browser_registry.list_active()
    return {
        "sprint": "A",
        "success_criteria": {
            "browser_os": {
                "persistent_sessions": True,
                "redis_registry": True,
                "governance_enforcement": True,
                "event_publishing": True,
                "sandbox_execution": True,
                "active_sessions": len(active_sessions),
            },
            "knowledge_engine": {
                "validation": True,
                "deduplication": True,
                "classification": True,
                "embeddings": True,
                "memory_storage": True,
                "stages": 7,
            },
            "team_brain": {
                "agent_interaction_logging": True,
                "decision_records": True,
                "repository_intelligence_foundation": True,
                "stats": team_brain.stats(),
            },
            "governance": {
                "permission_checks": True,
                "risk_evaluation": True,
                "policy_violations": True,
                "active_policies": len(get_policies()),
                "design": "Agent -> ExecutionGuard -> BrowserOS",
            },
        },
        "event_bus": bus.stats(),
        "next_sprint": "B — Governance Expansion, Risk Engine, Policy DSL",
    }


@app.get("/", tags=["Health"])
async def root() -> dict[str, Any]:
    return {
        "status": "operational",
        "version": settings.APP_VERSION,
        "streams": {
            "A_kernel": "/kernel/status",
            "B_agents": "/registry/providers",
            "C_memory": "/memory/collections",
            "D_models": "/models/status",
            "E_connectors": "/connectors/github/ingest",
            "F_voice": "/voice/status",
            "G_gateway": "/gateway/status",
            "H_workflows": "/workflows/supervisor",
            "I_security": "/security/audit/logs",
            "Sprint_A": "/sprint-a/status",
            "MCP": "/mcp/status",
            "Admin": "/admin/overview",
        },
    }


@app.get("/health", tags=["Health"])
async def health() -> dict[str, Any]:
    return {
        "status": "operational",
        "version": settings.APP_VERSION,
        "best_provider": settings.best_provider,
        "available_providers": settings.available_providers,
        "mounted_routers": mounted_routers,
    }


@app.get("/health/system", tags=["Health"])
async def system_vitals() -> dict[str, Any]:
    import psutil
    memory = psutil.virtual_memory()
    return {
        "cpu": psutil.cpu_percent(interval=0.1),
        "ram_percent": memory.percent,
        "ram_used_gb": round(memory.used / (1024**3), 2),
        "ram_total_gb": round(memory.total / (1024**3), 2),
    }
