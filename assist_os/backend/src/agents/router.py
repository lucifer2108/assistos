"""
ASSIST OS — Agent API Router (v2.0)
Exposes Planner, Coder, Executor, and multi-LLM chat endpoints.
"""
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from src.agents.llm_router import llm_chat, available_providers, LLMProvider
from src.agents.planner import PlannerAgent
from src.agents.coder import CoderAgent
from src.agents.executor import ExecutorAgent

router = APIRouter(prefix="/agents", tags=["Agents"])


# ── Request / Response schemas ────────────────────────────────────────────────
class ChatRequest(BaseModel):
    message: str
    system: str = ""
    provider: str = LLMProvider.OLLAMA


class PlanRequest(BaseModel):
    goal: str
    provider: str = LLMProvider.OLLAMA


class CodeRequest(BaseModel):
    task: str
    language: str = "python"
    provider: str = LLMProvider.GROQ


class RefineRequest(BaseModel):
    code: str
    feedback: str
    language: str = "python"
    provider: str = LLMProvider.GROQ


class ExecuteRequest(BaseModel):
    code: str
    auto_fix: bool = False


class RunAndCodeRequest(BaseModel):
    task: str
    language: str = "python"
    execute: bool = True
    provider: str = LLMProvider.GROQ


# ── Endpoints ─────────────────────────────────────────────────────────────────
@router.get("/providers")
async def list_providers():
    """Returns which LLM providers are configured and ready."""
    return {"providers": available_providers()}


@router.post("/chat")
async def agent_chat(req: ChatRequest):
    """
    Universal chat endpoint. Supports Ollama, Groq, and Gemini.
    Specify provider: 'ollama' | 'groq' | 'gemini'
    """
    try:
        response = await llm_chat(req.message, system=req.system, provider=req.provider)
        return {"response": response, "provider": req.provider}
    except Exception as e:
        raise HTTPException(status_code=502, detail=f"LLM error: {str(e)}")


@router.post("/plan")
async def plan_task(req: PlanRequest):
    """
    Decomposes a high-level goal into structured subtasks using the Planner Agent.
    """
    try:
        planner = PlannerAgent(provider=req.provider)
        subtasks = await planner.decompose(req.goal)
        return {
            "goal": req.goal,
            "subtasks": subtasks,
            "count": len(subtasks),
            "provider": req.provider,
        }
    except Exception as e:
        raise HTTPException(status_code=502, detail=f"Planner error: {str(e)}")


@router.post("/code/generate")
async def generate_code(req: CodeRequest):
    """
    Generates code for a given task. Uses Groq by default for speed.
    """
    try:
        coder = CoderAgent(provider=req.provider)
        result = await coder.generate(req.task, language=req.language)
        return result
    except Exception as e:
        raise HTTPException(status_code=502, detail=f"Coder error: {str(e)}")


@router.post("/code/refine")
async def refine_code(req: RefineRequest):
    """
    Iteratively refines code based on feedback or error messages.
    """
    try:
        coder = CoderAgent(provider=req.provider)
        result = await coder.refine(req.code, req.feedback, language=req.language)
        return result
    except Exception as e:
        raise HTTPException(status_code=502, detail=f"Refine error: {str(e)}")


@router.post("/execute")
async def execute_code(req: ExecuteRequest):
    """
    Executes Python code in an isolated sandbox with timeout enforcement.
    Set auto_fix=true to attempt LLM-assisted repair on failure.
    """
    try:
        executor = ExecutorAgent()
        if req.auto_fix:
            coder = CoderAgent()
            result = await executor.run_and_fix(req.code, coder_agent=coder)
        else:
            result = await executor.run_python(req.code)
        return result
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Executor error: {str(e)}")


@router.post("/run")
async def generate_and_run(req: RunAndCodeRequest):
    """
    Full pipeline: generate code from task description → execute → return results.
    The most powerful single endpoint in ASSIST OS.
    """
    try:
        coder = CoderAgent(provider=req.provider)
        code_result = await coder.generate(req.task, language=req.language)
        code = code_result["code"]

        if not req.execute or req.language != "python":
            return {"code": code, "executed": False, "language": req.language}

        executor = ExecutorAgent()
        exec_result = await executor.run_and_fix(code, coder_agent=coder)

        return {
            "task": req.task,
            "code": exec_result.get("final_code", code),
            "stdout": exec_result["stdout"],
            "stderr": exec_result["stderr"],
            "success": exec_result["success"],
            "fix_attempts": exec_result.get("fix_attempts", 0),
            "provider": req.provider,
        }
    except Exception as e:
        raise HTTPException(status_code=502, detail=f"Run pipeline error: {str(e)}")
