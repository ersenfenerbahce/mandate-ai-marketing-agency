from __future__ import annotations

import os
from pathlib import Path
from typing import Any

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"
MEDIA_DIR = DATA_DIR / "videos"
EXPORT_DIR = DATA_DIR / "exports"
FRONTEND_DIR = BASE_DIR / "frontend"
DB_PATH = DATA_DIR / "agency.db"
ENV_FILE = BASE_DIR / ".env"

DATA_DIR.mkdir(parents=True, exist_ok=True)
MEDIA_DIR.mkdir(parents=True, exist_ok=True)
EXPORT_DIR.mkdir(parents=True, exist_ok=True)


def load_dotenv_file() -> None:
    """Load simple KEY=VALUE lines from .env without overwriting existing env vars."""
    if not ENV_FILE.exists():
        return
    for raw_line in ENV_FILE.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip().strip('"').strip("'")
        if key and key not in os.environ and value:
            os.environ[key] = value


load_dotenv_file()


def get_runtime_config(db_settings: dict[str, str] | None = None) -> dict[str, Any]:
    """Resolve active $0 LLM provider and social connector readiness."""
    overrides = db_settings or {}

    def pick(name: str, default: str = "") -> str:
        val = overrides.get(name)
        if val is not None and val != "":
            return val
        return os.environ.get(name, default).strip()

    gemini_key = pick("GEMINI_API_KEY")
    groq_key = pick("GROQ_API_KEY")
    openrouter_key = pick("OPENROUTER_API_KEY")
    ollama_url = pick("OLLAMA_BASE_URL")
    preferred = pick("LLM_PROVIDER", "auto").lower()

    if preferred != "auto":
        active_provider = preferred
    elif gemini_key:
        active_provider = "gemini"
    elif groq_key:
        active_provider = "groq"
    elif openrouter_key:
        active_provider = "openrouter"
    elif ollama_url:
        active_provider = "ollama"
    else:
        active_provider = "studio_zero"

    return {
        "llm_provider": active_provider,
        "providers": {
            "studio_zero": {
                "name": "Built-in $0 Studio Engine",
                "configured": True,
                "cost_tier": "$0.00 / Always Ready",
                "model": "deterministic-creative-v1",
            },
            "gemini": {
                "name": "Google Gemini (AI Studio Free Tier)",
                "configured": bool(gemini_key),
                "cost_tier": "$0.00 Free Tier",
                "model": pick("GEMINI_MODEL", "gemini-2.5-flash"),
            },
            "groq": {
                "name": "Groq Cloud (Free Tier)",
                "configured": bool(groq_key),
                "cost_tier": "$0.00 Free Tier",
                "model": pick("GROQ_MODEL", "llama-3.3-70b-versatile"),
            },
            "openrouter": {
                "name": "OpenRouter (:free Models)",
                "configured": bool(openrouter_key),
                "cost_tier": "$0.00 Free Models",
                "model": pick("OPENROUTER_MODEL", "meta-llama/llama-3.3-70b-instruct:free"),
            },
            "ollama": {
                "name": "Local Ollama",
                "configured": bool(ollama_url),
                "cost_tier": "$0.00 Local",
                "model": pick("OLLAMA_MODEL", "llama3.2"),
            },
        },
        "secrets": {
            "GEMINI_API_KEY": gemini_key,
            "GEMINI_MODEL": pick("GEMINI_MODEL", "gemini-2.5-flash"),
            "GROQ_API_KEY": groq_key,
            "GROQ_MODEL": pick("GROQ_MODEL", "llama-3.3-70b-versatile"),
            "OPENROUTER_API_KEY": openrouter_key,
            "OPENROUTER_MODEL": pick("OPENROUTER_MODEL", "meta-llama/llama-3.3-70b-instruct:free"),
            "OLLAMA_BASE_URL": ollama_url,
            "OLLAMA_MODEL": pick("OLLAMA_MODEL", "llama3.2"),
            "X_ACCESS_TOKEN": pick("X_ACCESS_TOKEN"),
            "YOUTUBE_ACCESS_TOKEN": pick("YOUTUBE_ACCESS_TOKEN"),
            "TIKTOK_ACCESS_TOKEN": pick("TIKTOK_ACCESS_TOKEN"),
        },
        "connectors": {
            "x": {
                "label": "X / Twitter",
                "live_ready": bool(pick("X_ACCESS_TOKEN")),
                "mode": "LIVE_API" if pick("X_ACCESS_TOKEN") else "READY_QUEUE",
                "free_note": "Free tier supports tweet writes; without a key, 1-click X Web Intent + copy queue works at $0.",
            },
            "youtube": {
                "label": "YouTube Shorts",
                "live_ready": bool(pick("YOUTUBE_ACCESS_TOKEN")),
                "mode": "LIVE_API" if pick("YOUTUBE_ACCESS_TOKEN") else "READY_QUEUE",
                "free_note": "YouTube Data API v3 free daily quota; without a key, MP4 + title/description bundle is ready to upload.",
            },
            "tiktok": {
                "label": "TikTok",
                "live_ready": bool(pick("TIKTOK_ACCESS_TOKEN")),
                "mode": "LIVE_API" if pick("TIKTOK_ACCESS_TOKEN") else "READY_QUEUE",
                "free_note": "Content Posting API uploads to Drafts inbox; without a key, 9:16 MP4 + caption bundle exports cleanly.",
            },
            "linkedin": {
                "label": "LinkedIn",
                "live_ready": False,
                "mode": "READY_QUEUE",
                "free_note": "Copy-ready executive announcement & share intent.",
            },
            "instagram": {
                "label": "Instagram Reels",
                "live_ready": False,
                "mode": "READY_QUEUE",
                "free_note": "Uses the rendered 9:16 MP4 + Reel caption pack.",
            },
        },
    }
