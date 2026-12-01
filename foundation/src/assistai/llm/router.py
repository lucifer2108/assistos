"""
ModelRouter — the sovereign kernel's single point of contact with model backends.

Callers (the agent loop, the API server) never talk to Ollama or any external
API directly. They call ModelRouter.chat(...) and the router decides which
backend serves the request, and falls back automatically if the primary
backend is unreachable. This keeps every model swap a config change, not a
code change, per the ASSIST OS design principle of models being subordinate
capabilities rather than peers.
"""
from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Any, Iterator

import httpx

from assistai.config import Settings


@dataclass
class ChatResult:
    content: str
    model: str
    backend: str


class ModelRouter:
    def __init__(self, settings: Settings):
        self.settings = settings

    # ---------- public API ----------

    def chat(self, messages: list[dict[str, str]], model: str | None = None,
              temperature: float = 0.7) -> ChatResult:
        target_model = model or self.settings.default_model
        if self.settings.llm_backend == "openai_compatible" and self.settings.fallback_base_url:
            return self._chat_openai_compatible(
                messages, self.settings.fallback_model or target_model, temperature
            )
        try:
            return self._chat_ollama(messages, target_model, temperature)
        except Exception as primary_error:
            if self.settings.fallback_base_url:
                try:
                    return self._chat_openai_compatible(
                        messages, self.settings.fallback_model or target_model, temperature
                    )
                except Exception as fallback_error:
                    raise RuntimeError(
                        f"Primary backend (ollama) failed: {primary_error}; "
                        f"fallback backend also failed: {fallback_error}"
                    ) from fallback_error
            raise RuntimeError(
                f"Model backend unreachable: {primary_error}. "
                f"Is Ollama running at {self.settings.ollama_base_url}? "
                f"(Try: ollama serve   /   ollama pull {target_model})"
            ) from primary_error

    def stream_chat(self, messages: list[dict[str, str]], model: str | None = None,
                     temperature: float = 0.7) -> Iterator[str]:
        """Yields text deltas. Falls back to non-streaming chat() on any error,
        yielding the full result once, so callers never crash mid-stream."""
        target_model = model or self.settings.default_model
        url = f"{self.settings.ollama_base_url}/api/chat"
        payload = {
            "model": target_model,
            "messages": messages,
            "stream": True,
            "options": {"temperature": temperature},
        }
        if self.settings.llm_backend == "openai_compatible":
            yield self.chat(messages, model=target_model, temperature=temperature).content
            return
        started = False
        try:
            with httpx.stream("POST", url, json=payload,
                               timeout=self.settings.request_timeout_s) as resp:
                resp.raise_for_status()
                for line in resp.iter_lines():
                    if not line:
                        continue
                    chunk = json.loads(line)
                    delta = chunk.get("message", {}).get("content", "")
                    if delta:
                        started = True
                        yield delta
                    if chunk.get("done"):
                        return
        except Exception:
            if started:
                raise  # partial text already sent; re-sending the full answer would duplicate it
            result = self.chat(messages, model=target_model, temperature=temperature)
            yield result.content

    def list_models(self) -> list[str]:
        try:
            resp = httpx.get(f"{self.settings.ollama_base_url}/api/tags", timeout=10)
            resp.raise_for_status()
            data = resp.json()
            return [m["name"] for m in data.get("models", [])] or [self.settings.default_model]
        except Exception:
            return [self.settings.default_model]

    # ---------- backends ----------

    def _chat_ollama(self, messages: list[dict[str, str]], model: str,
                      temperature: float) -> ChatResult:
        url = f"{self.settings.ollama_base_url}/api/chat"
        payload = {
            "model": model,
            "messages": messages,
            "stream": False,
            "options": {"temperature": temperature},
        }
        resp = httpx.post(url, json=payload, timeout=self.settings.request_timeout_s)
        resp.raise_for_status()
        data = resp.json()
        content = data.get("message", {}).get("content", "")
        return ChatResult(content=content, model=model, backend="ollama")

    def _chat_openai_compatible(self, messages: list[dict[str, str]], model: str,
                                 temperature: float) -> ChatResult:
        url = f"{self.settings.fallback_base_url.rstrip('/')}/chat/completions"
        headers = {"Authorization": f"Bearer {self.settings.fallback_api_key}"}
        payload = {"model": model, "messages": messages, "temperature": temperature}
        resp = httpx.post(url, json=payload, headers=headers,
                           timeout=self.settings.request_timeout_s)
        resp.raise_for_status()
        data = resp.json()
        content = data["choices"][0]["message"]["content"]
        return ChatResult(content=content, model=model, backend="openai_compatible")
