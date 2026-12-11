# SafetyManualAI ⛑

Thai chat assistant that answers questions from the safety manual in `docs/`, with page citations.

```
GitHub Pages (React)  --SSE-->  Hugging Face Space (FastAPI)
                                  ├─ hybrid retrieval: BM25 (pythainlp) + bge-m3, RRF
                                  └─ LLM (Gemini by default; Typhoon, Groq, OpenRouter,
                                     GitHub Models or local Ollama via LLM_PROVIDER), cites [หน้า N]
```

To compare models: `cd backend; .venv\Scripts\python -m eval.compare_llms` (see `backend/README.md`).

| Folder | What |
|---|---|
| `docs/` | Source PDFs. Add more and rebuild the index. |
| `backend/ingest/` | PDF → clean Thai text → chunks → `backend/index/` (run locally) |
| `backend/app/` | FastAPI RAG API (`/health`, `/chat`) |
| `backend/eval/` | Retrieval hit@k check |
| `frontend/` | Vite + React + Tailwind chat UI |

## Run locally

Backend (see `backend/README.md` for details):

```powershell
cd backend
python -m venv .venv
.venv\Scripts\pip install -r requirements-ingest.txt
copy .env.example .env    # add GEMINI_API_KEY
.venv\Scripts\uvicorn app.main:app --reload --port 7860
```

Frontend:

```powershell
cd frontend
npm install
npm run dev               # http://localhost:5173, talks to http://localhost:7860
```

## Update the manual

1. Put PDFs in `docs/`.
2. `cd backend; .venv\Scripts\python -m ingest.extract; .venv\Scripts\python -m ingest.build_index`
3. `.venv\Scripts\python -m eval.run_eval` to check retrieval.
4. Commit `backend/index/` and push; both workflows redeploy.

## Deploy (one-time setup)

**Hugging Face Space**
1. Create a Space: SDK **Gradio** (Blank), hardware **CPU basic (free)**, **Public**. The Space runs `backend/server.py`, which serves the API plus a small Gradio test page at `/`.
2. In the Space settings, add the secret for your provider (e.g. `GEMINI_API_KEY` or `TYPHOON_API_KEY`), variable `LLM_PROVIDER` if it isn't `gemini`, and variable `ALLOWED_ORIGINS=https://<github-user>.github.io`.
3. Create an HF **write** token.

**GitHub repo** (Settings → Secrets and variables → Actions)
- Secret `HF_TOKEN`: the HF write token
- Variable `HF_SPACE`: `<hf-user>/<space-name>`
- Variable `VITE_API_URL`: `https://<hf-user>-<space-name>.hf.space`
- Settings → Pages → Source: **GitHub Actions**

Push to `main`: `deploy-backend.yml` uploads `backend/` to the Space and `deploy-frontend.yml` publishes the site at `https://<github-user>.github.io/<repo>/`.

Free-tier notes: the Space sleeps after about 48 h idle (the UI shows "waking up" for about 30–60 s), and Gemini's free tier has per-minute and per-day limits (the API returns a Thai "quota full" message).
