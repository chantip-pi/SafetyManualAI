"""Hugging Face Space entry point (Gradio SDK runs app_file = server.py).

Serves the FastAPI RAG API from app/main.py (/health, /chat used by the React site)
and mounts a small Gradio chat page at / so the Space page itself is usable for testing.
"""
from __future__ import annotations

import os

import gradio as gr
import uvicorn
from starlette.concurrency import run_in_threadpool

from app import llm
from app.config import MAX_HISTORY_TURNS
from app.main import app as api
from app.retriever import get_retriever

try:
    # Preinstalled on HF Spaces, absent locally. ZeroGPU hardware refuses to start
    # unless at least one @spaces.GPU function exists. We don't need a GPU (bge-m3
    # runs on CPU), so this placeholder is never called and uses no GPU quota.
    import spaces

    @spaces.GPU
    def _zero_gpu_placeholder() -> None:
        return None
except ImportError:
    pass


async def respond(message: str, history: list[dict]):
    history = [
        {"role": m["role"], "content": m["content"]}
        for m in history
        if m.get("role") in ("user", "assistant") and isinstance(m.get("content"), str)
    ][-MAX_HISTORY_TURNS * 2 :]
    try:
        query = await llm.rewrite_question(message, history)
        chunks = await run_in_threadpool(get_retriever().search, query)
        text = ""
        async for token in llm.stream_answer(message, chunks, history):
            text += token
            yield text
        pages = sorted({c["page"] for c in chunks})
        yield f"{text}\n\n<sub>ค้นจากหน้า: {', '.join(map(str, pages))}</sub>"
    except llm.LLMError as err:
        yield f"⚠ {err}"


demo = gr.ChatInterface(
    respond,
    title="⛑ ผู้ช่วยคู่มือความปลอดภัยในการทำงาน (API test page)",
    description="หน้านี้ใช้ทดสอบเซิร์ฟเวอร์ · หน้าเว็บหลักอยู่บน GitHub Pages · API: /health, /chat",
    examples=["อุบัติเหตุจากการทำงานเกิดจากสาเหตุอะไรบ้าง", "เมื่อพบเหตุเพลิงไหม้ควรทำอย่างไร"],
)

# API routes were registered first, so /health and /chat take priority over the mount.
# ssr_mode=False is required: HF Spaces set GRADIO_SSR_MODE=true, which makes Gradio
# start a Node.js SSR server on port 7860 itself, so our uvicorn below can't bind it
# ("address already in use").
app = gr.mount_gradio_app(api, demo, path="/", ssr_mode=False)

if __name__ == "__main__":
    uvicorn.run(
        app,
        host=os.getenv("GRADIO_SERVER_NAME") or "0.0.0.0",
        port=int(os.getenv("GRADIO_SERVER_PORT") or os.getenv("PORT") or 7860),
    )
