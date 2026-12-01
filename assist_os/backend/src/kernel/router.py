"""ASSIST OS — Kernel API Router (v4.0 — Stream A)"""
from fastapi import APIRouter
from pydantic import BaseModel
from src.kernel.scheduler import kernel, TaskPriority

router = APIRouter(prefix="/kernel", tags=["AI Kernel"])


class CreateTaskRequest(BaseModel):
    goal: str
    agent_type: str = "planner"
    priority: TaskPriority = TaskPriority.NORMAL
    metadata: dict = {}


@router.post("/tasks")
async def create_task(req: CreateTaskRequest):
    """CreateTask() — Enqueues a new goal into the kernel task scheduler."""
    task = kernel.create_task(req.goal, req.agent_type, req.priority, req.metadata)
    return {"task_id": task.id, "status": task.status, "goal": task.goal}


@router.get("/tasks")
async def list_tasks(status: str | None = None):
    """Lists all kernel tasks, optionally filtered by status."""
    from src.kernel.scheduler import TaskStatus
    try:
        s = TaskStatus(status) if status else None
    except ValueError:
        from fastapi import HTTPException
        raise HTTPException(400, f"Unknown status {status!r}; use one of {[x.value for x in TaskStatus]}")
    return {"tasks": kernel.list_tasks(status=s)}


@router.get("/tasks/{task_id}")
async def get_task(task_id: str):
    task = kernel.get_task(task_id)
    if not task:
        from fastapi import HTTPException
        raise HTTPException(404, "Task not found")
    return task


@router.get("/route/{task_type}")
async def route_model(task_type: str):
    """RouteModel() — Returns optimal LLM provider for a given task type."""
    provider = kernel.route_model(task_type)
    return {"task_type": task_type, "recommended_provider": provider}


@router.get("/status")
async def kernel_status():
    """Full kernel health: task queue, event bus, memory allocation."""
    return kernel.kernel_status()
