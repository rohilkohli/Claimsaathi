"""Application settings loaded from environment / .env."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

ROOT_DIR = Path(__file__).resolve().parent.parent
load_dotenv(ROOT_DIR / ".env")


@dataclass(frozen=True)
class Settings:
    gemini_api_key: str
    model_fast: str
    model_reason: str
    model_fallback: str
    google_cloud_project: str
    bucket_name: str
    rules_path: Path
    sample_policy_path: Path
    local_store_dir: Path
    model_tts: str = "gemini-3.8-flash-tts"
    max_pdf_bytes: int = 10 * 1024 * 1024  # 10 MB
    rate_limit_max_requests: int = 30
    rate_limit_window_seconds: int = 300
    ttl_hours: int = 24


def get_settings() -> Settings:
    return Settings(
        gemini_api_key=os.environ.get("GEMINI_API_KEY", "").strip(),
        model_fast=os.environ.get("MODEL_FAST", "gemini-4-hydrogen").strip(),
        model_reason=os.environ.get("MODEL_REASON", "gemini-4-neon").strip(),
        model_fallback=os.environ.get("MODEL_FALLBACK", "gemini-3.8-flash").strip(),
        model_tts=os.environ.get("MODEL_TTS", "gemini-3.8-flash-tts").strip(),
        google_cloud_project=os.environ.get("GOOGLE_CLOUD_PROJECT", "geminisprint26del-4623").strip(),
        bucket_name=os.environ.get("BUCKET", "geminisprint26del-4623-policies").strip(),
        rules_path=ROOT_DIR / "rules.yaml",
        sample_policy_path=ROOT_DIR / "samples" / "sample_policy.pdf",
        local_store_dir=ROOT_DIR / ".tmp_cases",
        rate_limit_max_requests=int(os.environ.get("RATE_LIMIT_MAX_REQUESTS", "30")),
        rate_limit_window_seconds=int(os.environ.get("RATE_LIMIT_WINDOW_SECONDS", "300")),
    )
