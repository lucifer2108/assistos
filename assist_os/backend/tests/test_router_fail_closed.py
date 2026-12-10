"""Regression tests for explicit and automatic provider routing."""
import asyncio

import httpx
import pytest

from src.agents import llm_router as router


def test_unknown_provider_does_not_fallback(monkeypatch):
    calls = []

    async def provider(prompt, system):
        calls.append(prompt)
        return "unexpected"

    monkeypatch.setattr(router, "PROVIDERS", {"ollama": provider})
    result = asyncio.run(router.llm_chat_result("private prompt", provider="unsupported"))
    assert result == {"response": "Unsupported LLM provider.", "provider": "none", "error": True}
    assert calls == []


def test_explicit_failure_does_not_expose_credentials_or_fallback(monkeypatch):
    calls = []
    secret = "synthetic-test-secret"

    async def gemini(prompt, system):
        calls.append("gemini")
        request = httpx.Request("POST", "https://example.invalid/?key=" + secret)
        response = httpx.Response(401, request=request)
        response.raise_for_status()

    async def ollama(prompt, system):
        calls.append("ollama")
        return "unexpected"

    monkeypatch.setattr(router, "PROVIDERS", {"gemini": gemini, "ollama": ollama})
    result = asyncio.run(router.llm_chat_result("private prompt", provider="gemini"))
    assert result["error"] is True
    assert result["provider"] == "gemini"
    assert secret not in result["response"]
    assert "https://" not in result["response"]
    assert calls == ["gemini"]


def test_auto_falls_back_in_existing_order(monkeypatch):
    calls = []

    async def offline(prompt, system):
        calls.append("ollama")
        raise RuntimeError("offline")

    async def gemini(prompt, system):
        calls.append("gemini")
        return "result"

    monkeypatch.setattr(router, "PROVIDERS", {"ollama": offline, "gemini": gemini})
    monkeypatch.setattr(router, "GEMINI_KEY", "synthetic")
    result = asyncio.run(router.llm_chat_result("hello"))
    assert result == {"response": "result", "provider": "gemini", "error": False}
    assert calls == ["ollama", "gemini"]


@pytest.mark.parametrize("provider", ["github", "huggingface", ""])
def test_unimplemented_provider_is_not_auto(monkeypatch, provider):
    monkeypatch.setattr(router, "PROVIDERS", {})
    result = asyncio.run(router.llm_chat_result("hello", provider=provider))
    assert result["error"] is True
    assert result["provider"] == "none"


def test_explicit_supported_success(monkeypatch):
    async def local(prompt, system):
        return prompt + system

    monkeypatch.setattr(router, "PROVIDERS", {"ollama": local})
    result = asyncio.run(router.llm_chat_result("hello", " world", provider="ollama"))
    assert result == {"response": "hello world", "provider": "ollama", "error": False}
