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
