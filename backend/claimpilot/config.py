"""Application configuration loaded from environment variables."""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from decimal import Decimal
from pathlib import Path

from dotenv import load_dotenv

# Load a project .env for local runs; explicit process environment always wins.
load_dotenv()


def _env(primary: str, fallback: str | None = None, default: str = "") -> str:
    val = os.getenv(primary)
    if val is not None:
        return val
    if fallback is not None:
        fb = os.getenv(fallback)
        if fb is not None:
            return fb
    return default


@dataclass(frozen=True)
class Settings:
    env: str = field(default_factory=lambda: _env("CLAIMPILOT_ENV", default="development"))
    host: str = field(default_factory=lambda: _env("CLAIMPILOT_HOST", default="127.0.0.1"))
    port: int = field(default_factory=lambda: int(_env("CLAIMPILOT_PORT", default="8000")))
    database_url: str = field(
        default_factory=lambda: _env(
            "CLAIMPILOT_DB_URL",
            "DATABASE_URL",
            f"sqlite:///{Path.cwd() / 'data' / 'claimpilot.db'}",
        )
    )
    redis_url: str | None = field(
        default_factory=lambda: os.getenv("CLAIMPILOT_REDIS_URL") or os.getenv("REDIS_URL")
    )
    jwt_secret: str = field(
        default_factory=lambda: _env(
            "CLAIMPILOT_JWT_SECRET",
            "JWT_SECRET",
            "claimpilot-dev-secret-change-in-production-9f8e7d6c",
        )
    )
    jwt_expiry_minutes: int = field(
        default_factory=lambda: int(_env("CLAIMPILOT_JWT_EXPIRY_MINUTES", "JWT_EXPIRY_MINUTES", "480"))
    )
    upload_dir: str = field(
        default_factory=lambda: _env(
            "CLAIMPILOT_UPLOAD_DIR",
            "UPLOAD_DIR",
            str(Path.cwd() / "data" / "uploads"),
        )
    )
    max_upload_bytes: int = field(
        default_factory=lambda: int(
            _env("CLAIMPILOT_MAX_UPLOAD_BYTES", "MAX_UPLOAD_BYTES", str(5 * 1024 * 1024))
        )
    )
    manual_review_threshold_inr: Decimal = field(
        default_factory=lambda: Decimal(
            _env("CLAIMPILOT_MANUAL_REVIEW_THRESHOLD_INR", "MANUAL_REVIEW_THRESHOLD_INR", "50000")
        )
    )
    handler_approval_limit_inr: Decimal = field(
        default_factory=lambda: Decimal(
            _env("CLAIMPILOT_HANDLER_APPROVAL_LIMIT_INR", "HANDLER_APPROVAL_LIMIT_INR", "100000")
        )
    )
    min_ai_confidence: float = field(
        default_factory=lambda: float(_env("CLAIMPILOT_MIN_AI_CONFIDENCE", "MIN_AI_CONFIDENCE", "0.75"))
    )
    llm_api_key: str | None = field(
        default_factory=lambda: os.getenv("CLAIMPILOT_LLM_API_KEY") or os.getenv("LLM_API_KEY")
    )
    retry_base_delay_sec: float = field(
        default_factory=lambda: float(
            _env("CLAIMPILOT_RETRY_BASE_DELAY_SEC", "RETRY_BASE_DELAY_SEC", "0.05")
        )
    )
    frontend_dir: str = field(
        default_factory=lambda: _env(
            "CLAIMPILOT_FRONTEND_DIR",
            "FRONTEND_DIR",
            str(Path(__file__).resolve().parents[2] / "frontend"),
        )
    )
    workflow_llm_api_url: str | None = field(default_factory=lambda: os.getenv("CLAIMPILOT_WORKFLOW_LLM_API_URL"))
    ocr_provider: str = field(default_factory=lambda: _env("CLAIMPILOT_OCR_PROVIDER", default="heuristic").lower())
    vision_provider: str = field(default_factory=lambda: _env("CLAIMPILOT_VISION_PROVIDER", default="local").lower())
    ocr_api_url: str | None = field(default_factory=lambda: os.getenv("CLAIMPILOT_OCR_API_URL"))
    vision_api_url: str | None = field(default_factory=lambda: os.getenv("CLAIMPILOT_VISION_API_URL"))
    ai_api_key: str | None = field(
        default_factory=lambda: os.getenv("CLAIMPILOT_AI_API_KEY") or os.getenv("CLAIMPILOT_LLM_API_KEY")
    )
    execution_mode: str = field(default_factory=lambda: _env("CLAIMPILOT_EXECUTION_MODE", default="sync").lower())
    redis_stream_name: str = field(
        default_factory=lambda: _env("CLAIMPILOT_REDIS_STREAM", default="claimpilot:workflow:jobs")
    )
    redis_consumer_group: str = field(
        default_factory=lambda: _env("CLAIMPILOT_REDIS_CONSUMER_GROUP", default="claimpilot-workers")
    )
    worker_lease_seconds: int = field(
        default_factory=lambda: int(_env("CLAIMPILOT_WORKER_LEASE_SECONDS", default="90"))
    )
    worker_heartbeat_seconds: int = field(
        default_factory=lambda: int(_env("CLAIMPILOT_WORKER_HEARTBEAT_SECONDS", default="20"))
    )
    seed_demo_data: bool = field(
        default_factory=lambda: _env("CLAIMPILOT_SEED_DEMO", "SEED_DEMO_DATA", "true").lower()
        in {"1", "true", "yes"}
    )
