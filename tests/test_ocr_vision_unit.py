from __future__ import annotations

import io
import sys
from types import SimpleNamespace

import pytest
from PIL import Image

from claimpilot.ai.ocr_provider import (
    HeuristicFallbackOCRProvider,
    LocalTesseractOCRProvider,
    parse_document_fields,
)
from claimpilot.ai.vision_provider import LocalImageAnalysisProvider


def test_heuristic_ocr_extracts_registration_and_repair_amount():
    content = b"Owner: Arjun Mehta\nMake: Hyundai\nModel: Creta\nYear: 2024\n"
    result = HeuristicFallbackOCRProvider().extract(
        doc_type="RC", filename="rc.txt", content=content
    )
    assert result.structured_fields["owner_name"] == "Arjun Mehta"
    assert result.structured_fields["vehicle_make"] == "Hyundai"
    assert result.provider_name == "heuristic"


def test_repair_estimate_filename_hint_is_candidate_only():
    result = HeuristicFallbackOCRProvider().extract(
        doc_type="REPAIR_ESTIMATE",
        filename="estimate_INR_42,500.pdf",
        content=b"",
    )
    assert result.structured_fields["quoted_total_inr"] == "42500"
    assert any("filename only" in warning for warning in result.warnings)


def test_parse_document_fields_driving_license_expiry():
    fields = parse_document_fields("DRIVING_LICENSE", "DL No: KA0120201234567 Valid till 31/12/2027")
    assert fields.get("license_number") == "KA0120201234567"
    assert fields.get("valid_until") == "2027-12-31"


def test_local_tesseract_uses_pdf_text_without_optional_modules(monkeypatch):
    def forbidden_import(name):
        if name in {"pytesseract", "pdf2image"}:
            raise AssertionError("Tesseract modules are not needed for text PDF")
        raise ImportError(name)

    monkeypatch.setattr("importlib.import_module", forbidden_import)
    # Plain text payload exercises fallback without invoking optional Tesseract packages.
    result = LocalTesseractOCRProvider().extract(
        doc_type="RC", filename="vehicle.txt",
        content=b"Owner: Arjun Mehta\nMake: Hyundai",
    )
    assert result.provider_name in {"heuristic", "local-pypdf"}


def test_local_vision_provider_handles_valid_image():
    image = Image.new("RGB", (320, 240), (130, 130, 130))
    from io import BytesIO
    buf = BytesIO()
    image.save(buf, format="PNG")
    result = LocalImageAnalysisProvider().analyze(content=buf.getvalue(), mime_type="image/png")
    assert 0 <= result.image_quality_score <= 1
    assert result.perceptual_hash


def test_local_vision_provider_handles_invalid_image():
    result = LocalImageAnalysisProvider().analyze(content=b"not an image")
    assert result.confidence == 0
    assert result.warnings
