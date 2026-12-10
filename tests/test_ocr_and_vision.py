from __future__ import annotations

import io
from decimal import Decimal
from types import SimpleNamespace

import httpx
from PIL import Image, ImageDraw
from pypdf import PdfWriter
from pypdf.generic import DecodedStreamObject, DictionaryObject, NameObject

from claimpilot.ai.ocr_provider import CloudDocumentAIProvider, FallbackOCRProvider, HeuristicFallbackOCRProvider
from claimpilot.ai.vision_provider import LocalImageAnalysisProvider, MultimodalVisionProvider, FallbackVisionProvider, phash_distance
from claimpilot.agents.intelligence import analyze_photo_evidence, assess_claim_damage, extract_document_evidence
from claimpilot.agents.tools import ToolContext, checker_verify
from claimpilot.domain.enums import CheckerVerdict


def text_pdf(text: str) -> bytes:
    """Build a minimal valid PDF with an embedded Helvetica text page."""
    lines = text.splitlines()
    commands = ["BT /F1 11 Tf 72 720 Td"]
    for index, line in enumerate(lines):
        if index:
            commands.append("T*")
        # Some PDF text extractors concatenate adjacent Tj operands without line
        # separators; keep a real trailing word boundary between logical lines.
        escaped = line.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")
        if index < len(lines) - 1:
            escaped += " "
        commands.append(f"({escaped}) Tj")
    commands.append("ET")
    stream = " ".join(commands).encode("latin-1")
    objects = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Resources << /Font << /F1 4 0 R >> >> /Contents 5 0 R >>",
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>",
        b"<< /Length " + str(len(stream)).encode("ascii") + b" >>\nstream\n" + stream + b"\nendstream",
    ]
    pdf = bytearray(b"%PDF-1.4\n")
    offsets = [0]
    for number, obj in enumerate(objects, start=1):
        offsets.append(len(pdf))
        pdf.extend(f"{number} 0 obj\n".encode("ascii") + obj + b"\nendobj\n")
    xref_offset = len(pdf)
    pdf.extend(f"xref\n0 {len(objects) + 1}\n".encode("ascii"))
    pdf.extend(b"0000000000 65535 f \n")
    for offset in offsets[1:]:
        pdf.extend(f"{offset:010d} 00000 n \n".encode("ascii"))
    pdf.extend(
        f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\nstartxref\n{xref_offset}\n%%EOF".encode("ascii")
    )
    return bytes(pdf)


class MemoryStorage:
    def __init__(self, files):
        self.files = files

    def get_bytes(self, key):
        return self.files[key]


class MemoryRepo:
    def __init__(self):
        self.updates = {}
        self.events = []

    def update_document_intelligence(self, doc_id, **kwargs):
        self.updates[doc_id] = kwargs

    def append_audit(self, **kwargs):
        self.events.append(kwargs)

    def find_documents_by_hash(self, sha256_hash, *, exclude_claim_id=None):
        return []

    def list_documents_with_phash(self, *, exclude_claim_id=None):
        return []


def test_pdf_ocr_extracts_rc_dl_and_itemized_repair_fields():
    provider = HeuristicFallbackOCRProvider()
    rc = provider.extract(
        doc_type="RC", filename="rc.pdf",
        content=text_pdf("Registration No: MH12AB1234\nChassis No: ABCDE123456789\nOwner Name: Arjun Mehta"),
    )
    assert rc.structured_fields["vehicle_reg_no"] == "MH12AB1234"
    assert rc.structured_fields["chassis_no"] == "ABCDE123456789"
    assert rc.structured_fields["owner_name"] == "Arjun Mehta"

    dl = provider.extract(
        doc_type="DRIVING_LICENSE", filename="dl.pdf",
        content=text_pdf("DL No: KA0420200012345\nValid Till: 01/01/2025\nVehicle Class: LMV"),
    )
    assert dl.structured_fields["valid_until"] == "2025-01-01"
    assert dl.structured_fields["vehicle_class"] == "LMV"

    estimate = provider.extract(
        doc_type="REPAIR_ESTIMATE", filename="estimate.pdf",
        content=text_pdf("Front Bumper | Parts: INR 12000 | Labour: INR 1500\nGrand Total: INR 15930"),
    )
    item = estimate.structured_fields["line_items"][0]
    assert item["parts_cost"] == "12000"
    assert item["labor_cost"] == "1500"
    assert item["zone"] == "front_bumper"


def test_document_tool_cross_checks_rc_and_dl_and_audits_inference():
    repo = MemoryRepo()
    files = {
        "rc": text_pdf("Registration No: MH12AB1234"),
        "dl": text_pdf("DL No: KA0420200012345\nValid Till: 01/01/2025"),
    }
    docs = [
        {"id": "rc1", "doc_type": "RC", "original_filename": "rc.pdf", "storage_key": "rc", "mime_type": "application/pdf"},
        {"id": "dl1", "doc_type": "DRIVING_LICENSE", "original_filename": "dl.pdf", "storage_key": "dl", "mime_type": "application/pdf"},
    ]
    ctx = ToolContext(
        claim={"id": "clm-ocr", "incident_date": "2026-12-10"},
        policy={"vehicle_reg_no": "KA01AB1234"},
        documents=docs, repo=repo, storage=MemoryStorage(files),
        settings=SimpleNamespace(ocr_provider="heuristic"), trace_id="trace-ocr",
    )
    output = extract_document_evidence(ctx, ["RC", "DRIVING_LICENSE"])
    assert output["policy_mismatches"][0]["document_registration"] == "MH12AB1234"
    assert output["expired_dl_documents"][0]["valid_until"] == "2025-01-01"
    assert len(repo.events) == 2
    assert all(event["trace_id"] == "trace-ocr" for event in repo.events)


def image_bytes(quality: int) -> bytes:
    image = Image.new("RGB", (320, 240), (128, 128, 128))
    draw = ImageDraw.Draw(image)
    draw.rectangle((40, 40, 230, 150), fill=(220, 220, 220), outline=(0, 0, 0), width=9)
    draw.line((15, 205, 295, 80), fill=(0, 0, 0), width=11)
    stream = io.BytesIO()
    image.save(stream, format="JPEG", quality=quality)
    return stream.getvalue()


def test_perceptual_hash_detects_recompressed_near_duplicate():
    first, second = image_bytes(95), image_bytes(72)
    provider = LocalImageAnalysisProvider()
    a = provider.analyze(content=first, mime_type="image/jpeg")
    b = provider.analyze(content=second, mime_type="image/jpeg")
    assert a.perceptual_hash and b.perceptual_hash
    distance = phash_distance(a.perceptual_hash, b.perceptual_hash)
    assert distance is not None and distance <= 6

    repo = MemoryRepo()
    ctx = ToolContext(
        claim={"id": "clm-vision", "damaged_zones": ["front_bumper"]},
        policy={}, repo=repo,
        documents=[
            {"id": "p1", "doc_type": "DAMAGE_PHOTO", "sha256_hash": "sha-1", "storage_key": "a", "mime_type": "image/jpeg", "damage_zone": "front_bumper"},
            {"id": "p2", "doc_type": "DAMAGE_PHOTO", "sha256_hash": "sha-2", "storage_key": "b", "mime_type": "image/jpeg", "damage_zone": "front_bumper"},
        ],
        storage=MemoryStorage({"a": first, "b": second}),
        settings=SimpleNamespace(vision_provider="local"), trace_id="trace-vision",
    )
    report = analyze_photo_evidence(ctx)
    assert report["near_duplicate_photo_detected"] is True
    assert report["duplicate_hash_detected"] is False
    assert len(repo.events) == 2


def test_checker_blocks_ocr_and_vision_inconsistencies(app):
    policy = app.repo.get_policy("pol_comp_zerodep_01")
    ctx = ToolContext(
        claim={
            "id": "clm-ai-check", "claim_number": "CLM-AI",
            "incident_date": "2026-08-12", "incident_description": "Front bumper cracked.",
            "damaged_zones": ["front_bumper"], "third_party_involved": False, "language": "en",
        },
        policy=policy, documents=[], repo=app.repo, settings=app.settings, trace_id="trace-ai-check",
        step_outputs={
            "intake": {"injection_flagged": False},
            "policy_check": {"eligible": True},
            "doc_extraction": {
                "missing_docs": [],
                "policy_mismatches": [{"document_registration": "MH12AB1234", "policy_registration": "KA01AB1234"}],
                "expired_dl_documents": [{"valid_until": "2025-01-01"}],
            },
            "evidence": {
                "duplicate_hash_detected": False, "near_duplicate_photo_detected": True,
                "claim_zone_discrepancies": ["front_bumper"], "low_quality_document_ids": ["p1"],
            },
            "routing": {"next_status": "AWAITING_REVIEW"},
        },
    )
    result = checker_verify(ctx, {})
    codes = {item["code"] for item in result["findings"]}
    assert result["verdict"] == CheckerVerdict.BLOCK.value
    assert {"RC_POLICY_MISMATCH", "EXPIRED_DRIVING_LICENSE", "NEAR_DUPLICATE_PHOTO_PHASH",
            "VISION_CLAIM_ZONE_DISCREPANCY", "LOW_IMAGE_QUALITY"} <= codes


def test_cloud_ocr_schema_validation_and_provider_fallback():
    response_body = {
        "raw_text": "Registration No: KA01AB1234",
        "structured_fields": {"vehicle_reg_no": "KA01AB1234"},
        "confidence": 0.93, "provider_name": "mock-cloud", "page_count": 1, "warnings": [],
    }
    client = httpx.Client(transport=httpx.MockTransport(
        lambda request: httpx.Response(200, json=response_body)
    ))
    cloud = CloudDocumentAIProvider("https://ocr.example.test/extract", "test-key", client=client)
    response = cloud.extract(doc_type="RC", filename="rc.pdf", content=b"%PDF-test")
    assert response.provider_name == "mock-cloud"

    failing_client = httpx.Client(transport=httpx.MockTransport(
        lambda request: httpx.Response(503, json={"error": "offline"})
    ))
    failing = CloudDocumentAIProvider("https://ocr.example.test/extract", "test-key", client=failing_client)
    fallback = FallbackOCRProvider(failing, HeuristicFallbackOCRProvider())
    local = fallback.extract(doc_type="RC", filename="rc.txt", content=b"Registration No: KA01AB1234")
    assert local.provider_name == "heuristic"
    assert any("Primary OCR failed" in item for item in local.warnings)


def test_assessment_uses_extracted_line_items_and_irdai_math_only(app):
    policy = app.repo.get_policy("pol_comp_zerodep_01")
    ctx = ToolContext(
        claim={"id": "clm-assess", "incident_date": "2026-08-12", "damaged_zones": ["front_bumper"]},
        policy=policy, documents=[], settings=app.settings, trace_id="trace-assess",
        step_outputs={
            "policy_check": {"eligible": True},
            "doc_extraction": {"documents_extracted": [{
                "document_id": "repair-1", "extracted_fields": {"line_items": [{
                    "part_name": "Front Bumper", "zone": "front_bumper", "category": "PLASTIC_RUBBER",
                    "parts_cost": "12000", "labor_cost": "1500",
                }]}
            }]},
            "evidence": {},
        },
    )
    result = assess_claim_damage(ctx)
    assert result["source"] == "repair_estimate"
    assert result["line_items"][0]["parts_cost"] == "12000"
    assert Decimal(result["settlement"]["net_payable_estimate"]) >= Decimal("0")


def test_cloud_multimodal_vision_response_is_validated_and_falls_back():
    response_body = {
        "detected_zones": ["front_bumper"], "severity": "moderate",
        "damaged_parts": ["front bumper"], "image_quality_score": 0.91,
        "tamper_signals": [], "perceptual_hash": "0123456789abcdef",
        "confidence": 0.88, "provider_name": "mock-vision", "warnings": [],
    }
    client = httpx.Client(transport=httpx.MockTransport(
        lambda request: httpx.Response(200, json=response_body)
    ))
    cloud = MultimodalVisionProvider("https://vision.example.test/analyze", "test-key", client=client)
    result = cloud.analyze(content=b"image-bytes", mime_type="image/jpeg")
    assert result.provider_name == "mock-vision"
    assert result.detected_zones == ["front_bumper"]

    failing_client = httpx.Client(transport=httpx.MockTransport(
        lambda request: httpx.Response(503, json={"error": "offline"})
    ))
    failing = MultimodalVisionProvider(
        "https://vision.example.test/analyze", "test-key", client=failing_client
    )
    fallback = FallbackVisionProvider(failing, LocalImageAnalysisProvider())
    local = fallback.analyze(content=image_bytes(90), mime_type="image/jpeg")
    assert local.provider_name == "local-image-analysis"
    assert any("Primary vision failed" in warning for warning in local.warnings)
