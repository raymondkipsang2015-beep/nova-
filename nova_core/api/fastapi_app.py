"""Standalone FastAPI server exposing NOVA AI and OpenAI-compatible endpoints.

Run independently with:
    uvicorn nova_core.api.fastapi_app:app --host 0.0.0.0 --port 8000
"""

from __future__ import annotations

import time
import uuid
from typing import Any

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

from nova_core.config import NovaConfig
from nova_core.engine import NovaEngine

app = FastAPI(title="NOVA AI Independent Intelligence API", version="1.1.0")
_engine = NovaEngine(NovaConfig.from_env())


class ChatMessage(BaseModel):
    role: str
    content: str


class ChatCompletionRequest(BaseModel):
    model: str = "nova-1"
    messages: list[ChatMessage]
    temperature: float | None = Field(default=0.0)
    conversation_id: str | None = None
    reasoning_level: str | None = None


@app.get("/v1/models")
def list_models() -> dict[str, Any]:
    return {
        "object": "list",
        "data": [
            {
                "id": "nova-1",
                "object": "model",
                "created": 1735689600,
                "owned_by": "nova-independent-intelligence",
            }
        ],
    }


@app.post("/v1/chat/completions")
def chat_completions(req: ChatCompletionRequest) -> dict[str, Any]:
    if req.model != "nova-1":
        raise HTTPException(status_code=400, detail=f"Unsupported model '{req.model}'. Use 'nova-1'.")
    user_messages = [m.content for m in req.messages if m.role == "user"]
    if not user_messages:
        raise HTTPException(status_code=400, detail="At least one user message is required.")

    resp = _engine.process(
        user_query=user_messages[-1],
        conversation_id=req.conversation_id,
        level_override=req.reasoning_level,
    )
    return {
        "id": f"chatcmpl-{uuid.uuid4().hex[:16]}",
        "object": "chat.completion",
        "created": int(time.time()),
        "model": "nova-1",
        "choices": [
            {
                "index": 0,
                "message": {"role": "assistant", "content": resp.answer},
                "finish_reason": "stop",
            }
        ],
        "usage": {
            "prompt_tokens": len(user_messages[-1].split()),
            "completion_tokens": len(resp.answer.split()),
            "total_tokens": len(user_messages[-1].split()) + len(resp.answer.split()),
        },
        "nova_metadata": {
            "intent": resp.intent,
            "reasoning_level": resp.reasoning_level,
            "evidence_status": resp.evidence_status,
            "confidence": resp.confidence,
            "mode": resp.mode,
        },
    }
