"""FastAPI RAG API.

GET  /health  -> {"status": "ok" | "loading" | "error", "provider", "error"?}
POST /chat    -> text/event-stream
    event: citations  data: [{"page", "section", "snippet"}]
    event: token      data: {"t": "..."}
    event: error      data: {"message": "...", "status": 429}
    event: done       data: {}

Run locally:  uvicorn app.main:app --reload --port 7860
"""
from __future__ import annotations

import asyncio
import json
import threading
import traceback
from contextlib import asynccontextmanager
from typing import Literal

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, StreamingResponse
from pydantic import BaseModel, Field
from slowapi import Limiter
from slowapi.errors import RateLimitExceeded
from starlette.concurrency import run_in_threadpool

from app import llm
from app.config import ALLOWED_ORIGINS, MAX_HISTORY_TURNS, RATE_LIMIT
from app.retriever import get_retriever

_ready = threading.Event()
_warm_up_error: str | None = None


def _warm_up() -> None:
    global _warm_up_error
    try:
        get_retriever()
    except Exception as err:  # surface the failure in /health instead of "loading" forever
        traceback.print_exc()
        _warm_up_error = f"{type(err).__name__}: {err}"
        return
    _ready.set()


@asynccontextmanager
async def lifespan(_: FastAPI):
    # Load the embedding model in the background so /health answers immediately.
    threading.Thread(target=_warm_up, daemon=True).start()
    yield


def client_ip(request: Request) -> str:
    fwd = request.headers.get("x-forwarded-for")
    if fwd:
        return fwd.split(",")[0].strip()
    return request.client.host if request.client else "unknown"


limiter = Limiter(key_func=client_ip)
app = FastAPI(title="SafetyManualAI", lifespan=lifespan)
app.state.limiter = limiter
app.add_middleware(
    CORSMiddleware,
    allow_origins=ALLOWED_ORIGINS,
    allow_methods=["GET", "POST"],
    allow_headers=["Content-Type"],
)


@app.exception_handler(RateLimitExceeded)
async def rate_limited(_: Request, __: RateLimitExceeded) -> JSONResponse:
    return JSONResponse(
        {"message": "ส่งคำถามถี่เกินไป กรุณารอสักครู่แล้วลองใหม่"}, status_code=429
    )


class Message(BaseModel):
    role: Literal["user", "assistant"]
    content: str = Field(max_length=4000)


class ChatRequest(BaseModel):
    question: str = Field(min_length=1, max_length=1000)
    history: list[Message] = Field(default_factory=list, max_length=40)


def sse(event: str, data) -> str:
    return f"event: {event}\ndata: {json.dumps(data, ensure_ascii=False)}\n\n"


@app.get("/health")
async def health() -> dict:
    try:
        provider = llm.get_provider().label
    except llm.LLMError as err:
        provider = f"error: {err}"
    if _warm_up_error:
        return {"status": "error", "error": _warm_up_error, "provider": provider}
    return {"status": "ok" if _ready.is_set() else "loading", "provider": provider}


@app.post("/chat")
@limiter.limit(RATE_LIMIT)
async def chat(request: Request, body: ChatRequest) -> StreamingResponse:
    history = [m.model_dump() for m in body.history][-MAX_HISTORY_TURNS * 2 :]

    async def events():
        try:
            if not _ready.is_set():
                await asyncio.to_thread(_ready.wait, 300)
            query = await llm.rewrite_question(body.question, history)
            chunks = await run_in_threadpool(get_retriever().search, query)
            yield sse(
                "citations",
                [
                    {
                        "source": c["source"],
                        "page": c["page"],
                        "section": c["section"],
                        "snippet": c["text"][:200],
                    }
                    for c in chunks
                ],
            )
            async for token in llm.stream_answer(body.question, chunks, history):
                yield sse("token", {"t": token})
        except llm.LLMError as err:
            yield sse("error", {"message": str(err), "status": err.status})
        except Exception:  # noqa: BLE001
            yield sse("error", {"message": "เกิดข้อผิดพลาดภายในเซิร์ฟเวอร์", "status": 500})
        yield sse("done", {})

    return StreamingResponse(
        events(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )
