"""
ASSIST OS — MCP Server Bridge (v4.0 — Stream A / Step 11)
Exposes ASSIST OS internals to Cline IDE via Model Context Protocol.
Connect Cline to: http://localhost:8000/mcp
"""
from fastapi import APIRouter
from pydantic import BaseModel
from src.kernel.scheduler import kernel
from src.memory.memory_manager import MemoryManager

router = APIRouter(prefix="/mcp", tags=["MCP Server"])

class MemorySearchRequest(BaseModel):
    query: str; top_k: int = 5; collection: str = "default"

@router.post("/tools/memory_search")
async def mcp_memory_search(req: MemorySearchRequest):
    mm = MemoryManager(collection=req.collection)
    results = await mm.recall_as_context(req.query, top_k=req.top_k)
    return {"tool": "memory_search", "query": req.query, "results": results}

class MemoryStoreRequest(BaseModel):
    text: str; metadata: dict = {}; collection: str = "default"

@router.post("/tools/memory_store")
async def mcp_memory_store(req: MemoryStoreRequest):
    mm = MemoryManager(collection=req.collection)
    result = await mm.store(req.text, metadata=req.metadata)
    return {"tool": "memory_store", "result": result}

class AgentChatRequest(BaseModel):
    prompt: str; system: str = ""; provider: str = "auto"

@router.post("/tools/agent_chat")
async def mcp_agent_chat(req: AgentChatRequest):
    from src.models.router import route
    result = await route(req.prompt, req.system, req.provider)
    return {"tool": "agent_chat", "response": result.get("response"), "provider": result.get("provider")}

class KernelTaskRequest(BaseModel):
    goal: str; agent_type: str = "planner"

@router.post("/tools/create_task")
async def mcp_create_task(req: KernelTaskRequest):
    task = kernel.create_task(req.goal, req.agent_type)
    return {"tool": "create_task", "task_id": task.id, "status": task.status}

@router.get("/status")
async def mcp_status():
    return {
        "status": "online", "protocol": "Model Context Protocol",
        "version": "4.0.0",
        "tools": ["memory_search", "memory_store", "agent_chat", "create_task"],
        "kernel": kernel.kernel_status(),
        "setup": "Configure Cline: http://localhost:8000/mcp",
    }
