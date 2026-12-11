import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

BACKEND_DIR = Path(__file__).resolve().parents[1]
load_dotenv(BACKEND_DIR / ".env")


def env(name: str, default: str = "") -> str:
    """Like os.getenv, but trims stray spaces/newlines (common when pasting into the HF
    Space settings), and an empty value (e.g. `GEMINI_MODEL=` in .env) means "use the default"."""
    return (os.getenv(name) or "").strip() or default


INDEX_DIR = BACKEND_DIR / "index"
EMBED_MODEL = env("EMBED_MODEL", "BAAI/bge-m3")


@dataclass(frozen=True)
class ProviderPreset:
    kind: str  # "gemini" (google-genai SDK) or "openai" (OpenAI-compatible chat API)
    key_env: str  # env var holding the API key ("" = no key needed)
    model_env: str  # env var that overrides the default model
    default_model: str
    base_url: str = ""
    base_url_env: str = ""


# Model names change often: check each provider's model list and override with the *_MODEL env var.
PROVIDERS: dict[str, ProviderPreset] = {
    "gemini": ProviderPreset("gemini", "GEMINI_API_KEY", "GEMINI_MODEL", "gemini-2.5-flash"),
    "typhoon": ProviderPreset(
        "openai", "TYPHOON_API_KEY", "TYPHOON_MODEL",
        "typhoon-v2.5-30b-a3b-instruct", "https://api.opentyphoon.ai/v1",
    ),
    "groq": ProviderPreset(
        "openai", "GROQ_API_KEY", "GROQ_MODEL",
        "llama-3.3-70b-versatile", "https://api.groq.com/openai/v1",
    ),
    "openrouter": ProviderPreset(
        "openai", "OPENROUTER_API_KEY", "OPENROUTER_MODEL",
        "meta-llama/llama-3.3-70b-instruct:free", "https://openrouter.ai/api/v1",
    ),
    "github": ProviderPreset(
        "openai", "GITHUB_MODELS_TOKEN", "GITHUB_MODELS_MODEL",
        "openai/gpt-4.1-mini", "https://models.github.ai/inference",
    ),
    # Local only: the free HF Space can't reach your PC.
    "ollama": ProviderPreset(
        "openai", "", "OLLAMA_MODEL",
        "gemma4:e4b", "http://localhost:11434/v1", "OLLAMA_BASE_URL",
    ),
}

LLM_PROVIDER = env("LLM_PROVIDER", "gemini").lower()

ALLOWED_ORIGINS = [
    o.strip()
    for o in env("ALLOWED_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173").split(",")
    if o.strip()
]

TOP_K = int(env("TOP_K", "5"))
MAX_HISTORY_TURNS = 4
RATE_LIMIT = env("RATE_LIMIT", "10/minute")
