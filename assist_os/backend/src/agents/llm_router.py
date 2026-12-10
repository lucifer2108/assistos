"""Unified provider router for ASSIST OS."""
import os
from enum import StrEnum

import httpx

OLLAMA_BASE_URL = os.getenv("OLLAMA_BASE_URL", os.getenv("OLLAMA_HOST", "http://127.0.0.1:11434")).rstrip("/")
OLLAMA_MODEL = os.getenv("OLLAMA_MODEL", "qwen2.5-coder:3b")
GEMINI_KEY = os.getenv("GEMINI_API_KEY", "")
GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-2.5-flash")
GROQ_KEY = os.getenv("GROQ_API_KEY", "")
GROQ_MODEL = os.getenv("GROQ_MODEL", "openai/gpt-oss-120b")
OPENROUTER_KEY = os.getenv("OPENROUTER_API_KEY", "")
OPENROUTER_MODEL = os.getenv("OPENROUTER_MODEL", "openai/gpt-oss-20b:free")


class LLMProvider(StrEnum):
    AUTO = "auto"
    OLLAMA = "ollama"
    GEMINI = "gemini"
    GROQ = "groq"
    OPENROUTER = "openrouter"


async def _ollama(prompt: str, system: str) -> str:
    messages = ([{"role": "system", "content": system}] if system else []) + [{"role": "user", "content": prompt}]
    async with httpx.AsyncClient(timeout=20.0) as client:
        response = await client.post(
            f"{OLLAMA_BASE_URL}/api/chat",
            json={"model": OLLAMA_MODEL, "messages": messages, "stream": False},
        )
        response.raise_for_status()
        return response.json()["message"]["content"]


async def _gemini(prompt: str, system: str) -> str:
    if not GEMINI_KEY:
        raise RuntimeError("GEMINI_API_KEY is not configured")
    full_prompt = f"{system}\n\n{prompt}" if system else prompt
    async with httpx.AsyncClient(timeout=30.0) as client:
        response = await client.post(
            f"https://generativelanguage.googleapis.com/v1beta/models/{GEMINI_MODEL}:generateContent",
            params={"key": GEMINI_KEY},
            json={"contents": [{"parts": [{"text": full_prompt}]}], "generationConfig": {"maxOutputTokens": 2048}},
        )
        response.raise_for_status()
        return response.json()["candidates"][0]["content"]["parts"][0]["text"]


async def _groq(prompt: str, system: str) -> str:
    if not GROQ_KEY:
        raise RuntimeError("GROQ_API_KEY is not configured")
    messages = ([{"role": "system", "content": system}] if system else []) + [{"role": "user", "content": prompt}]
    async with httpx.AsyncClient(timeout=30.0) as client:
        response = await client.post(
            "https://api.groq.com/openai/v1/chat/completions",
            headers={"Authorization": f"Bearer {GROQ_KEY}"},
            json={"model": GROQ_MODEL, "messages": messages, "max_tokens": 2048},
        )
        response.raise_for_status()
        return response.json()["choices"][0]["message"]["content"]


async def _openrouter(prompt: str, system: str) -> str:
    if not OPENROUTER_KEY:
        raise RuntimeError("OPENROUTER_API_KEY is not configured")
    messages = ([{"role": "system", "content": system}] if system else []) + [{"role": "user", "content": prompt}]
    async with httpx.AsyncClient(timeout=30.0) as client:
        response = await client.post(
            "https://openrouter.ai/api/v1/chat/completions",
            headers={"Authorization": f"Bearer {OPENROUTER_KEY}", "HTTP-Referer": "http://127.0.0.1:3000"},
            json={"model": OPENROUTER_MODEL, "messages": messages, "max_tokens": 2048},
        )
        response.raise_for_status()
        return response.json()["choices"][0]["message"]["content"]


PROVIDERS = {
    "ollama": _ollama,
    "gemini": _gemini,
    "groq": _groq,
    "openrouter": _openrouter,
}


def provider_status() -> dict[str, dict[str, str | bool]]:
    return {
        "ollama": {"configured": True, "model": OLLAMA_MODEL},
        "gemini": {"configured": bool(GEMINI_KEY), "model": GEMINI_MODEL},
        "groq": {"configured": bool(GROQ_KEY), "model": GROQ_MODEL},
        "openrouter": {"configured": bool(OPENROUTER_KEY), "model": OPENROUTER_MODEL},
    }


def available_providers() -> list[str]:
    status = provider_status()
    return [name for name, details in status.items() if details["configured"]]


async def llm_chat_result(prompt: str, system: str = "", provider: str = LLMProvider.AUTO) -> dict:
    """Route a prompt. Auto fallback order: Ollama, Gemini, Groq, OpenRouter."""
    requested = str(provider)
    if requested != "auto":
        # An explicit selection must never silently route prompts elsewhere.
        if requested not in PROVIDERS:
            return {"response": "Unsupported LLM provider.", "provider": "none", "error": True}
        try:
            return {"response": await PROVIDERS[requested](prompt, system), "provider": requested, "error": False}
        except Exception:
            # Provider exceptions may contain request URLs, credentials or prompt data.
            return {"response": f"[{requested} error: provider request failed]", "provider": requested, "error": True}

    for name in ("ollama", "gemini", "groq", "openrouter"):
        try:
            if name != "ollama" and not provider_status()[name]["configured"]:
                continue
            return {"response": await PROVIDERS[name](prompt, system), "provider": name, "error": False}
        except Exception:
            continue
    return {"response": "No LLM provider is currently reachable.", "provider": "none", "error": True}


async def llm_chat(prompt: str, system: str = "", provider: str = LLMProvider.AUTO) -> str:
    return (await llm_chat_result(prompt, system, provider))["response"]
