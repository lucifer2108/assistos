import json
import time
import uuid
from typing import Any, Dict, List, Optional, Union
from fastapi import APIRouter
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
from app.services import llm, kernel
from app.agents import runtime
from app.tools.registry import registry

openai_router = APIRouter()

class ChatMessage(BaseModel):
    role: str
    # OpenAI allows content to be null (tool calls) or a list of typed parts (multimodal)
    content: Optional[Union[str, List[Dict[str, Any]]]] = None

    def text(self) -> str:
        if isinstance(self.content, str):
            return self.content
        if isinstance(self.content, list):
            return " ".join(p.get("text", "") for p in self.content if isinstance(p, dict) and p.get("type") == "text")
        return ""

class ChatCompletionRequest(BaseModel):
    model: str = "assist-kernel-default"
    messages: list[ChatMessage]
    stream: bool = False
    temperature: float = 0.2
    tools: Optional[List[Dict[str, Any]]] = None

@openai_router.get("/v1/models")
def list_models() -> dict[str, Any]:
    return {
        "object": "list",
        "data": llm.list_available_models(),
    }

@openai_router.post("/v1/chat/completions")
def chat_completions(body: ChatCompletionRequest):
    user_msg = next((m.text() for m in reversed(body.messages) if m.role == "user" and m.text()), "Hello")
    # Route through Layer 0 Clarity + Agent Runtime
    kernel.validate_transition(None, kernel.Stage.CLARITY)
    session_state = runtime.start(goal=user_msg)
    routed_model = llm.select_model("coding" if "code" in user_msg.lower() else "chat")
    synthesis = session_state.get("artifacts", {}).get("synthesis", {})
    reply_text = (
        f"[ASSIST OS Kernel | Session {session_state['session_id']} | Model {routed_model}] "
        f"{synthesis.get('summary', 'Processed request through Layer 0 pipeline.')}"
    )
    completion_id = f"chatcmpl-{uuid.uuid4().hex[:12]}"
    created = int(time.time())

    if body.stream:
        def event_stream():
            tokens = reply_text.split(" ")
            role_chunk = {
                "id": completion_id,
                "object": "chat.completion.chunk",
                "created": created,
                "model": body.model,
                "choices": [{"index": 0, "delta": {"role": "assistant", "content": ""}, "finish_reason": None}],
            }
            yield f"data: {json.dumps(role_chunk)}\n\n"
            for i, tok in enumerate(tokens):
                chunk = {
                    "id": completion_id,
                    "object": "chat.completion.chunk",
                    "created": created,
                    "model": body.model,
                    "choices": [
                        {
                            "index": 0,
                            "delta": {"content": tok + (" " if i < len(tokens) - 1 else "")},
                            "finish_reason": None,
                        }
                    ],
                }
                yield f"data: {json.dumps(chunk)}\n\n"
            done_chunk = {
                "id": completion_id,
                "object": "chat.completion.chunk",
                "created": created,
                "model": body.model,
                "choices": [{"index": 0, "delta": {}, "finish_reason": "stop"}],
            }
            yield f"data: {json.dumps(done_chunk)}\n\n"
            yield "data: [DONE]\n\n"

        return StreamingResponse(
            event_stream(),
            media_type="text/event-stream",
            headers={
                "Cache-Control": "no-cache",
                "X-Accel-Buffering": "no",
                "X-Assist-Session-ID": session_state["session_id"],
            },
        )

    return {
        "id": completion_id,
        "object": "chat.completion",
        "created": created,
        "model": body.model,
        "session_id": session_state["session_id"],
        "trace_id": session_state["trace_id"],
        "choices": [
            {
                "index": 0,
                "message": {"role": "assistant", "content": reply_text},
                "finish_reason": "stop",
            }
        ],
        "usage": {"prompt_tokens": len(user_msg.split()), "completion_tokens": len(reply_text.split()), "total_tokens": len(user_msg.split()) + len(reply_text.split())},
        "available_tools": len(registry.list_tools()),
    }
