"""Application settings from environment variables (.env)."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

BACKEND_DIR = Path(__file__).resolve().parent.parent
PROJECT_DIR = BACKEND_DIR.parent

# .env in the backend folder, with the project root as fallback.
load_dotenv(BACKEND_DIR / ".env")
load_dotenv(PROJECT_DIR / ".env")


def _int(name: str, default: int) -> int:
    raw = os.getenv(name)
    if raw is None or not raw.strip():
        return default
    try:
        return int(raw)
    except ValueError:
        return default


def _float(name: str, default: float) -> float:
    raw = os.getenv(name)
    if raw is None or not raw.strip():
        return default
    try:
        return float(raw)
    except ValueError:
        return default


def _bool(name: str, default: bool) -> bool:
    raw = os.getenv(name)
    if raw is None or not raw.strip():
        return default
    return raw.strip().lower() in {"1", "true", "ja", "yes", "on"}


def _origins(raw: str) -> tuple[str, ...]:
    items = [o.strip() for o in raw.split(",") if o.strip()]
    return tuple(items)


DEFAULT_SYSTEM_PROMPT = (
    "You are a helpful, precise assistant. "
    "Answer in the user's language, briefly where you can and thoroughly where you must. "
    "Use markdown for structure and put code in fenced code blocks with the correct language."
)


@dataclass(frozen=True)
class Settings:
    """Immutable configuration, read once at startup."""

    ollama_base_url: str = os.getenv("OLLAMA_BASE_URL", "http://127.0.0.1:11434").rstrip("/")
    ollama_model: str = os.getenv("OLLAMA_MODEL", "llama3.2")
    # Context window in tokens. Ollama's own default (often 4096) silently drops
    # the oldest messages of a long conversation.
    ollama_num_ctx: int = _int("OLLAMA_NUM_CTX", 16_384)
    database_url: str = os.getenv("DATABASE_URL", "sqlite+aiosqlite:///./chat.db")
    # Second provider (OpenAI-compatible). Only active when the URL is set.
    openai_base_url: str = os.getenv("OPENAI_BASE_URL", "").rstrip("/")
    openai_api_key: str = os.getenv("OPENAI_API_KEY", "")
    openai_model: str = os.getenv("OPENAI_MODEL", "gpt-4o-mini")
    temperature: float = _float("LLM_TEMPERATURE", 0.7)
    max_tokens: int = _int("LLM_MAX_TOKENS", 1024)
    rate_limit_per_minute: int = _int("RATE_LIMIT_PER_MINUTE", 20)
    embed_model: str = os.getenv("EMBED_MODEL", "nomic-embed-text")
    max_document_chars: int = _int("MAX_DOCUMENT_CHARS", 200_000)
    max_upload_bytes: int = _int("MAX_UPLOAD_BYTES", 25_000_000)
    ocr_enabled: bool = _bool("OCR_ENABLED", True)
    ocr_language: str = os.getenv("OCR_LANGUAGE", "nld+eng")
    ocr_max_pages: int = _int("OCR_MAX_PAGES", 20)
    ocr_tessdata_dir: str = os.getenv("OCR_TESSDATA_DIR", "tessdata")
    rag_chunks: int = _int("RAG_CHUNKS", 4)
    max_input_chars: int = _int("MAX_INPUT_CHARS", 24_000)
    max_messages: int = _int("MAX_MESSAGES", 60)
    request_timeout: float = _float("REQUEST_TIMEOUT", 180.0)
    system_prompt: str = os.getenv("SYSTEM_PROMPT", DEFAULT_SYSTEM_PROMPT)
    allowed_origins: tuple[str, ...] = _origins(
        os.getenv(
            "ALLOWED_ORIGINS",
            "http://localhost:5173,http://127.0.0.1:5173",
        )
    )
    frontend_dist: Path = PROJECT_DIR / "frontend" / "dist"


settings = Settings()
