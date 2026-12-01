"""
ASSIST OS — Model Router (v4.0 — Stream D)
Intelligent routing across all LLM providers.
Smart routing: research→gemini, coding→groq, reasoning→github, private→ollama
"""
import os, httpx
from fastapi import APIRouter
from pydantic import BaseModel
from typing import Literal

OLLAMA_HOST = os.getenv("OLLAMA_HOST", "http://localhost:11434")
OLLAMA_MODEL = os.getenv("OLLAMA_MODEL", "mistral")
GROQ_API_KEY = os.getenv("GROQ_API_KEY", "")
GROQ_MODEL = os.getenv("GROQ_MODEL", "llama-3.3-70b-versatile")
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "")
GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-1.5-flash")
GITHUB_TOKEN = os.getenv("GITHUB_TOKEN", "")
GITHUB_MODEL = os.getenv("GITHUB_MODEL", "gpt-4o")
OPENROUTER_KEY = os.getenv("OPENROUTER_API_KEY", "")
OPENROUTER_MODEL = os.getenv("OPENROUTER_MODEL", "meta-llama/llama-3.2-3b-instruct:free")
HF_API_KEY = os.getenv("HF_API_KEY", "")

Provider = Literal["ollama","groq","gemini","github","openrouter","huggingface","auto"]

router = APIRouter(prefix="/models", tags=["Model Router — Stream D"])

async def _ollama(prompt, system=""):
    msgs = ([{"role":"system","content":system}] if system else []) + [{"role":"user","content":prompt}]
    async with httpx.AsyncClient(timeout=120) as c:
        r = await c.post(f"{OLLAMA_HOST}/api/chat", json={"model":OLLAMA_MODEL,"messages":msgs,"stream":False})
        r.raise_for_status(); return r.json()["message"]["content"]

async def _groq(prompt, system=""):
    if not GROQ_API_KEY: raise ValueError("GROQ_API_KEY not set")
    msgs = ([{"role":"system","content":system}] if system else []) + [{"role":"user","content":prompt}]
    async with httpx.AsyncClient(timeout=60) as c:
        r = await c.post("https://api.groq.com/openai/v1/chat/completions", headers={"Authorization":f"Bearer {GROQ_API_KEY}"}, json={"model":GROQ_MODEL,"messages":msgs,"max_tokens":2048})
        r.raise_for_status(); return r.json()["choices"][0]["message"]["content"]

async def _gemini(prompt, system=""):
    if not GEMINI_API_KEY: raise ValueError("GEMINI_API_KEY not set")
    full = f"{system}\n\n{prompt}" if system else prompt
    async with httpx.AsyncClient(timeout=60) as c:
        r = await c.post(f"https://generativelanguage.googleapis.com/v1beta/models/{GEMINI_MODEL}:generateContent", params={"key":GEMINI_API_KEY}, json={"contents":[{"parts":[{"text":full}]}],"generationConfig":{"maxOutputTokens":2048}})
        r.raise_for_status(); return r.json()["candidates"][0]["content"]["parts"][0]["text"]

async def _github_models(prompt, system=""):
    if not GITHUB_TOKEN: raise ValueError("GITHUB_TOKEN not set")
    msgs = ([{"role":"system","content":system}] if system else []) + [{"role":"user","content":prompt}]
    async with httpx.AsyncClient(timeout=60) as c:
        r = await c.post("https://models.inference.ai.azure.com/chat/completions", headers={"Authorization":f"Bearer {GITHUB_TOKEN}"}, json={"model":GITHUB_MODEL,"messages":msgs,"max_tokens":2048})
        r.raise_for_status(); return r.json()["choices"][0]["message"]["content"]

async def _openrouter(prompt, system=""):
    if not OPENROUTER_KEY: raise ValueError("OPENROUTER_API_KEY not set")
    msgs = ([{"role":"system","content":system}] if system else []) + [{"role":"user","content":prompt}]
    async with httpx.AsyncClient(timeout=60) as c:
        r = await c.post("https://openrouter.ai/api/v1/chat/completions", headers={"Authorization":f"Bearer {OPENROUTER_KEY}","HTTP-Referer":"https://assist-os.local"}, json={"model":OPENROUTER_MODEL,"messages":msgs})
        r.raise_for_status(); return r.json()["choices"][0]["message"]["content"]

PROVIDER_FNS = {"ollama":_ollama,"groq":_groq,"gemini":_gemini,"github":_github_models,"openrouter":_openrouter}
PRIORITY_ORDER = ["groq","gemini","github","openrouter","ollama"]

async def route(prompt: str, system: str = "", provider: str = "auto") -> dict:
    from src.agents.llm_router import llm_chat_result
    return await llm_chat_result(prompt, system, provider)

def provider_status() -> dict:
    from src.agents.llm_router import provider_status as unified_status
    status = {}
    for name, details in unified_status().items():
        status[name] = {
            "available": bool(details["configured"]),
            "configured": bool(details["configured"]),
            "model": details["model"],
        }
    status["ollama"]["available"] = True
    return status

# ── FastAPI endpoints ─────────────────────────────────────────────────────────
class ChatRequest(BaseModel):
    prompt: str; system: str = ""; provider: str = "auto"

@router.post("/chat")
async def model_chat(req: ChatRequest):
    return await route(req.prompt, req.system, req.provider)

@router.get("/status")
async def model_status():
    return {"providers": provider_status()}
