"""
ASSIST OS — Sprint A · LLM Router (lightweight stub)
Full router in v4. This stub provides the interface Sprint A modules need.
"""
import os
import httpx
from enum import StrEnum

OLLAMA_HOST  = os.getenv("OLLAMA_HOST", "http://localhost:11434")
OLLAMA_MODEL = os.getenv("OLLAMA_MODEL", "mistral")
GROQ_KEY     = os.getenv("GROQ_API_KEY", "")
GROQ_MODEL   = os.getenv("GROQ_MODEL", "llama-3.3-70b-versatile")
GEMINI_KEY   = os.getenv("GEMINI_API_KEY", "")


class LLMProvider(StrEnum):
    OLLAMA     = "ollama"
    GROQ       = "groq"
    GEMINI     = "gemini"
    TOGETHER   = "together"
    COHERE     = "cohere"
    OPENROUTER = "openrouter"
    GITHUB     = "github"
    CLOUDFLARE = "cloudflare"
    AUTO       = "auto"


def available_providers() -> list[str]:
    """Providers that are usable right now (Ollama is always assumed local)."""
    out = [LLMProvider.OLLAMA.value]
    if GROQ_KEY:
        out.insert(0, LLMProvider.GROQ.value)
    if GEMINI_KEY:
        out.append(LLMProvider.GEMINI.value)
    return out


async def llm_chat(prompt: str, system: str = "", provider: str = LLMProvider.OLLAMA) -> str:
    """Unified LLM call — tries requested provider then falls back to Ollama."""
    if provider == LLMProvider.GROQ and GROQ_KEY:
        try:
            msgs = ([{"role":"system","content":system}] if system else []) + [{"role":"user","content":prompt}]
            async with httpx.AsyncClient(timeout=60) as c:
                r = await c.post("https://api.groq.com/openai/v1/chat/completions",
                    headers={"Authorization":f"Bearer {GROQ_KEY}"},
                    json={"model":GROQ_MODEL,"messages":msgs,"max_tokens":2048})
                r.raise_for_status()
                return r.json()["choices"][0]["message"]["content"]
        except Exception:
            pass

    if provider == LLMProvider.GEMINI and GEMINI_KEY:
        try:
            full = f"{system}\n\n{prompt}" if system else prompt
            async with httpx.AsyncClient(timeout=60) as c:
                r = await c.post(
                    f"https://generativelanguage.googleapis.com/v1beta/models/gemini-1.5-flash:generateContent",
                    params={"key": GEMINI_KEY},
                    json={"contents":[{"parts":[{"text":full}]}]})
                r.raise_for_status()
                return r.json()["candidates"][0]["content"]["parts"][0]["text"]
        except Exception:
            pass

    # Default: Ollama
    try:
        msgs = ([{"role":"system","content":system}] if system else []) + [{"role":"user","content":prompt}]
        async with httpx.AsyncClient(timeout=120) as c:
            r = await c.post(f"{OLLAMA_HOST}/api/chat",
                json={"model":OLLAMA_MODEL,"messages":msgs,"stream":False})
            r.raise_for_status()
            return r.json()["message"]["content"]
    except Exception as e:
        return f"[LLM unavailable: {e}]"
