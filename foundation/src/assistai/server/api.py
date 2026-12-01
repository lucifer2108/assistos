"""
OpenAI-compatible HTTP surface for ASSIST OS.

Open WebUI (and anything else that speaks the OpenAI Chat Completions API)
can point at this server as a "custom OpenAI API" connection:

    Base URL:  http://localhost:8800/v1
    API Key:   whatever ASSISTAI_API_KEY is set to (config/.env)

Every request is routed through the sovereign kernel (Runtime -> AgentLoop ->
ModelRouter) rather than talking to Ollama directly, so memory, tools, and
governance stay in the loop even when the front end is Open WebUI.
"""
from __future__ import annotations

import hmac
import json
import time
import uuid
from typing import Any, Dict, List, Optional, Union

from fastapi import FastAPI, Header, HTTPException, Request
from fastapi.responses import StreamingResponse
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from assistai.core import Runtime
from assistai.config import Settings


class ChatMessage(BaseModel):
    role: str
    content: Optional[Union[str, List[Dict[str, Any]]]] = None  # OpenAI allows null / typed parts

    def text(self) -> str:
        if isinstance(self.content, str):
            return self.content
        if isinstance(self.content, list):
            return " ".join(
                p.get("text", "")
                for p in self.content
                if isinstance(p, dict) and p.get("type") == "text"
            )
        return ""


class ChatCompletionRequest(BaseModel):
    model: Optional[str] = None
    messages: List[ChatMessage]
    stream: bool = False
    temperature: float = 0.7
    user: Optional[str] = None  # used as the memory session id if present


def _check_auth(settings: Settings, authorization: Optional[str]) -> None:
    if not settings.api_key:
        return  # auth disabled
    expected = f"Bearer {settings.api_key}"
    if not hmac.compare_digest((authorization or "").encode(), expected.encode()):
        raise HTTPException(status_code=401, detail="Invalid API key")


def create_app(settings: Optional[Settings] = None) -> FastAPI:
    runtime = Runtime(settings)
    settings = runtime.settings
    app = FastAPI(title="ASSIST OS", version="0.1.0")

    app.add_middleware(
        CORSMiddleware,
        allow_origins=list(settings.cors_origins),
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.exception_handler(RuntimeError)
    async def runtime_error_handler(request: Request, exc: RuntimeError):
        from fastapi.responses import JSONResponse
        return JSONResponse(
            status_code=502,
            content={"error": {"message": str(exc), "type": "backend_unreachable"}},
        )

    @app.get("/health")
    def health():
        return {"status": "ok", "app": settings.app_name, "environment": settings.environment}

    @app.get("/v1/models")
    def list_models(authorization: Optional[str] = Header(default=None)):
        _check_auth(settings, authorization)
        models = runtime.router.list_models()
        now = int(time.time())
        return {
            "object": "list",
            "data": [
                {"id": m, "object": "model", "created": now, "owned_by": "assist-os"}
                for m in models
            ],
        }

    @app.post("/v1/chat/completions")
    async def chat_completions(
        body: ChatCompletionRequest,
        authorization: Optional[str] = Header(default=None),
    ):
        _check_auth(settings, authorization)

        if not body.messages:
            raise HTTPException(status_code=400, detail="messages must not be empty")

        last_user_msg = next(
            (m.text() for m in reversed(body.messages) if m.role == "user" and m.text().strip()), None
        )
        if last_user_msg is None:
            raise HTTPException(status_code=400, detail="no user message found")

        if body.user:
            session_id, history = body.user, None
        else:
            session_id = "stateless"
            history = [
                {"role": m.role, "content": m.text()}
                for m in body.messages
                if m.role in ("user", "assistant", "system") and m.text()
            ]

        completion_id = f"chatcmpl-{uuid.uuid4().hex[:24]}"
        created = int(time.time())
        model_name = body.model or settings.default_model

        if body.stream:
            def _chunk(delta: dict, finish: Optional[str] = None) -> str:
                return "data: " + json.dumps({
                    "id": completion_id,
                    "object": "chat.completion.chunk",
                    "created": created,
                    "model": model_name,
                    "choices": [{"index": 0, "delta": delta, "finish_reason": finish}],
                }) + "\n\n"

            def event_stream():
                yield _chunk({"role": "assistant", "content": ""})
                try:
                    for delta in runtime.agent.run_stream(
                        last_user_msg, session_id=session_id, model=body.model, history=history
                    ):
                        yield _chunk({"content": delta})
                except Exception as exc:
                    yield _chunk({"content": f"\n[error: {exc}]"})
                yield _chunk({}, "stop")
                yield "data: [DONE]\n\n"

            return StreamingResponse(event_stream(), media_type="text/event-stream")

        result = runtime.agent.run(last_user_msg, session_id=session_id, model=body.model, history=history)
        return {
            "id": completion_id,
            "object": "chat.completion",
            "created": created,
            "model": result.model,
            "choices": [
                {
                    "index": 0,
                    "message": {"role": "assistant", "content": result.output},
                    "finish_reason": "stop",
                }
            ],
            "usage": {"prompt_tokens": 0, "completion_tokens": 0, "total_tokens": 0},
        }

    return app
