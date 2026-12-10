from decimal import Decimal

from dotenv import load_dotenv

from claimpilot.config import Settings


def test_dotenv_values_are_available_to_settings(monkeypatch, tmp_path):
    key = "CLAIMPILOT_MANUAL_REVIEW_THRESHOLD_INR"
    monkeypatch.setenv(key, "50000")
    env_file = tmp_path / ".env"
    env_file.write_text(f"{key}=72500\n", encoding="utf-8")

    load_dotenv(env_file, override=True)

    assert Settings().manual_review_threshold_inr == Decimal("72500")


def test_environment_fallback_and_explicit_override(monkeypatch):
    """Configuration prefers CLAIMPILOT_* and falls back to deployment aliases."""
    monkeypatch.delenv("CLAIMPILOT_DB_URL", raising=False)
    monkeypatch.setenv("DATABASE_URL", "postgresql://localhost/claimpilot_test")
    monkeypatch.delenv("CLAIMPILOT_JWT_EXPIRY_MINUTES", raising=False)
    monkeypatch.setenv("JWT_EXPIRY_MINUTES", "45")
    monkeypatch.setenv("CLAIMPILOT_MANUAL_REVIEW_THRESHOLD_INR", "60000")
    monkeypatch.setenv("MANUAL_REVIEW_THRESHOLD_INR", "90000")
    settings = Settings()
    assert settings.database_url == "postgresql://localhost/claimpilot_test"
    assert settings.jwt_expiry_minutes == 45
    assert settings.manual_review_threshold_inr == Decimal("60000")
    monkeypatch.setenv("CLAIMPILOT_DB_URL", "sqlite:///override.db")
    assert Settings().database_url == "sqlite:///override.db"


def test_boolean_and_provider_settings_are_normalized(monkeypatch):
    monkeypatch.setenv("CLAIMPILOT_SEED_DEMO", "No")
    monkeypatch.setenv("CLAIMPILOT_OCR_PROVIDER", "CLOUD")
    monkeypatch.setenv("CLAIMPILOT_VISION_PROVIDER", "LOCAL")
    monkeypatch.setenv("CLAIMPILOT_EXECUTION_MODE", "REDIS")
    monkeypatch.setenv("CLAIMPILOT_WORKER_LEASE_SECONDS", "120")
    monkeypatch.setenv("CLAIMPILOT_WORKER_HEARTBEAT_SECONDS", "30")
    settings = Settings()
    assert settings.seed_demo_data is False
    assert settings.ocr_provider == "cloud"
    assert settings.vision_provider == "local"
    assert settings.execution_mode == "redis"
    assert settings.worker_lease_seconds == 120
    assert settings.worker_heartbeat_seconds == 30
    monkeypatch.setenv("CLAIMPILOT_SEED_DEMO", "YES")
    assert Settings().seed_demo_data is True
