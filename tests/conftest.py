"""Shared pytest fixtures for ClaimPilot unit and end-to-end WSGI API tests."""

from __future__ import annotations

import io
from decimal import Decimal
from PIL import Image, ImageDraw
from pathlib import Path
from typing import Any

import pytest
from werkzeug.test import Client

from claimpilot.api.http_app import ClaimPilotWSGIApp, create_app
from claimpilot.config import Settings


@pytest.fixture()
def settings(tmp_path: Path) -> Settings:
    db_file = tmp_path / "test_claimpilot.db"
    upload_dir = tmp_path / "uploads"
    frontend_dir = Path(__file__).resolve().parents[1] / "frontend"
    return Settings(
        env="test",
        database_url=f"sqlite:///{db_file}",
        upload_dir=str(upload_dir),
        frontend_dir=str(frontend_dir),
        jwt_secret="test-secret-key-at-least-32-bytes-long-1234",
        jwt_expiry_minutes=60,
        manual_review_threshold_inr=Decimal("50000"),
        handler_approval_limit_inr=Decimal("100000"),
        max_upload_bytes=1024 * 1024,
        retry_base_delay_sec=0.001,
        seed_demo_data=True,
    )


@pytest.fixture()
def app(settings: Settings) -> ClaimPilotWSGIApp:
    return create_app(settings)


@pytest.fixture()
def client(app: ClaimPilotWSGIApp) -> Client:
    return Client(app)


def auth_headers(client: Client, email: str, password: str) -> dict[str, str]:
    resp = client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": password},
    )
    assert resp.status_code == 200, resp.get_data(as_text=True)
    token = resp.get_json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture()
def customer_headers(client: Client) -> dict[str, str]:
    return auth_headers(client, "arjun.mehta@example.in", "Customer@123")


@pytest.fixture()
def customer_hi_headers(client: Client) -> dict[str, str]:
    return auth_headers(client, "meera.iyer@example.in", "Customer@123")


@pytest.fixture()
def handler_headers(client: Client) -> dict[str, str]:
    return auth_headers(client, "priya.sharma@claimpilot.in", "Handler@123")


@pytest.fixture()
def admin_headers(client: Client) -> dict[str, str]:
    return auth_headers(client, "vikram.rao@claimpilot.in", "Admin@123")


def sample_jpeg_bytes(seed: bytes = b"demo") -> bytes:
    # Valid deterministic image content is required for pHash and quality analysis.
    import hashlib
    digest = hashlib.sha256(seed).digest()
    image = Image.new("RGB", (320, 240), (128, 128, 128))
    draw = ImageDraw.Draw(image)
    x1, y1 = 35 + digest[0] % 25, 35 + digest[1] % 25
    draw.rectangle((x1, y1, x1 + 155, y1 + 90), fill=(220, 220, 220), outline=(0, 0, 0), width=9)
    draw.line((20 + digest[2] % 20, 190, 285, 115 + digest[3] % 40), fill=(0, 0, 0), width=10)
    buffer = io.BytesIO()
    image.save(buffer, format="JPEG", quality=92)
    return buffer.getvalue()


def sample_png_bytes(seed: bytes = b"demo") -> bytes:
    image = Image.new("RGB", (200, 160), (128, 128, 128))
    ImageDraw.Draw(image).rectangle((25, 25, 150, 120), fill=(220, 220, 220), outline=(0, 0, 0), width=7)
    buffer = io.BytesIO()
    image.save(buffer, format="PNG")
    return buffer.getvalue()


def sample_pdf_bytes(seed: bytes = b"demo") -> bytes:
    return b"%PDF-1.4\n1 0 obj\n<< /Type /Catalog >>\nendobj\n%" + seed + b"\n%%EOF"


def upload_doc(
    client: Client,
    headers: dict[str, str],
    claim_id: str,
    *,
    doc_type: str,
    filename: str,
    content: bytes,
    damage_zone: str | None = None,
) -> Any:
    data: dict[str, Any] = {
        "doc_type": doc_type,
        "file": (io.BytesIO(content), filename),
    }
    if damage_zone:
        data["damage_zone"] = damage_zone
    return client.post(
        f"/api/v1/claims/{claim_id}/documents",
        headers=headers,
        data=data,
        content_type="multipart/form-data",
    )
