---
title: SafetyManualAI API
emoji: ⛑
colorFrom: green
colorTo: yellow
sdk: gradio
sdk_version: "6.33.0"
python_version: "3.11"
app_file: server.py
pinned: false
---

# SafetyManualAI: RAG API

FastAPI service that answers Thai questions about the safety manual using hybrid retrieval (BM25 + bge-m3) and Gemini.

The YAML header above is the Hugging Face Space config (Gradio SDK, entry `server.py`); keep it at the top of this file.
`server.py` serves the same FastAPI app plus a Gradio test chat at `/`. Run it locally with `python server.py` (set `PORT` to change the port from 7860).
It mounts Gradio with `ssr_mode=False` on purpose. Spaces set `GRADIO_SSR_MODE=true`, which would start a Node server on port 7860 and block uvicorn. It also defines a never-called `@spaces.GPU` placeholder so the Space can start on ZeroGPU hardware.
The `Dockerfile` is only for hosts that offer Docker; the Gradio Space ignores it.

## Local development

```powershell
python -m venv .venv
.venv\Scripts\pip install -r requirements-ingest.txt
copy .env.example .env   # then put your GEMINI_API_KEY in .env

# Rebuild the index after changing anything in ../docs
.venv\Scripts\python -m ingest.extract
.venv\Scripts\python -m ingest.build_index

# Try retrieval only (no Gemini needed)
.venv\Scripts\python -m app.retriever "เมื่อพบเหตุเพลิงไหม้ควรทำอย่างไร"

# Run the API
.venv\Scripts\uvicorn app.main:app --reload --port 7860
```

## Choosing the LLM

Set `LLM_PROVIDER` to `gemini` (default), `typhoon`, `groq`, `openrouter`, `github` or `ollama`, and set that provider's key. The provider list, key names and default models are in `app/config.py`, and every key is listed in `.env.example`. `GET /health` shows which provider and model are active.

Compare providers on the same questions and the same retrieved context:

```powershell
.venv\Scripts\python -m eval.compare_llms                        # every provider with a key (+ Ollama if running)
.venv\Scripts\python -m eval.compare_llms -p gemini,typhoon -n 5 # chosen providers, first 5 questions
```

The script prints a score table and writes the full answers side by side to `eval/results/compare-<time>.md`.

## Space secrets / variables

| Name | Kind | Value |
|---|---|---|
| `LLM_PROVIDER` | variable (optional) | default `gemini` |
| `GEMINI_API_KEY` (or the chosen provider's key) | secret | key from that provider |
| `ALLOWED_ORIGINS` | variable | `https://<github-user>.github.io` |
| `GEMINI_MODEL` / `<PROVIDER>_MODEL` | variable (optional) | override the default model |
