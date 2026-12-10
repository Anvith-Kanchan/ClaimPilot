"""Bounded OCR adapters: extract evidence fields only, never policy or payout decisions."""
from __future__ import annotations

import base64
import importlib
import io
import re
from datetime import datetime
from decimal import Decimal, InvalidOperation
from typing import Any, Protocol

from pydantic import BaseModel, ConfigDict, Field


class OCRResult(BaseModel):
    model_config = ConfigDict(extra="forbid")
    raw_text: str = ""
    structured_fields: dict[str, Any] = Field(default_factory=dict)
    confidence: float = Field(default=0.0, ge=0.0, le=1.0)
    provider_name: str
    page_count: int = Field(default=0, ge=0)
    warnings: list[str] = Field(default_factory=list)


class OCRProvider(Protocol):
    def extract(self, *, doc_type: str, filename: str, content: bytes, mime_type: str | None = None) -> OCRResult: ...


REG_RE = re.compile(r"\b[A-Z]{2}\s?\d{1,2}\s?[A-Z]{1,3}\s?\d{4}\b", re.I)
DATE_RE = r"(\d{1,2}[/-]\d{1,2}[/-]\d{4}|\d{4}-\d{2}-\d{2})"
TOTAL_RE = re.compile(r"(?:grand\s*total|estimate\s*total|total\s*amount|net\s*total)\s*[:=-]?\s*(?:INR|RS\.?|₹)?\s*([0-9][0-9,]*(?:\.\d{1,2})?)", re.I)
ITEM_RE = re.compile(
    r"(?P<name>[A-Za-z][A-Za-z0-9 /()._-]{2,55})\s*(?:\||;)\s*parts?\s*[:=-]\s*(?:INR|RS\.?|₹)?\s*(?P<parts>[0-9][0-9,]*(?:\.\d{1,2})?)\s*(?:\||;)\s*labou?r\s*[:=-]\s*(?:INR|RS\.?|₹)?\s*(?P<labor>[0-9][0-9,]*(?:\.\d{1,2})?)",
    re.I,
)


def _date_iso(raw: str) -> str | None:
    for fmt in ("%Y-%m-%d", "%d/%m/%Y", "%d-%m-%Y"):
        try:
            return datetime.strptime(raw, fmt).date().isoformat()
        except ValueError:
            continue
    return None


def _decimal_string(raw: str) -> str:
    try:
        return str(Decimal(raw.replace(",", "")))
    except InvalidOperation:
        return "0"


def _part_taxonomy(name: str) -> tuple[str, str]:
    word = name.lower()
    if any(x in word for x in ("glass", "windshield", "window")):
        return "GLASS", "windshield"
    if "bumper" in word:
        return "PLASTIC_RUBBER", "rear_bumper" if "rear" in word else "front_bumper"
    if any(x in word for x in ("lamp", "mirror", "plastic")):
        return "PLASTIC_RUBBER", "headlamp" if "lamp" in word else "side_mirror"
    if "bonnet" in word:
        return "METAL", "bonnet"
    if "fender" in word:
        return "METAL", "fender"
    if "door" in word:
        return "METAL", "left_door" if "left" in word else "right_door"
    return "METAL", "general"


def parse_document_fields(doc_type: str, text: str) -> dict[str, Any]:
    fields: dict[str, Any] = {}
    if doc_type == "RC":
        reg = REG_RE.search(text.upper())
        if reg:
            fields["vehicle_reg_no"] = re.sub(r"\s+", "", reg.group(0))
        chassis = re.search(r"\bchassis\s*(?:no\.?\s*)?[:#-]\s*([A-Z0-9-]{8,25})\b", text, re.I)
        owner = re.search(
            r"\bowner(?:\s+name)?\s*[:#-]\s*([A-Za-z][A-Za-z .'-]{2,80}?)(?=\s+(?:make|model|year|mfg)\s*[:#-]|$)",
            text, re.I,
        )
        make = re.search(r"\bmake\s*[:#-]\s*([A-Za-z0-9 ._-]{2,50}?)(?=\s+(?:model|year|mfg)\s*[:#-]|$)", text, re.I)
        model = re.search(r"\bmodel\s*[:#-]\s*([A-Za-z0-9 ._-]{2,50}?)(?=\s+(?:year|mfg)\s*[:#-]|$)", text, re.I)
        if chassis:
            fields["chassis_no"] = chassis.group(1).strip().upper()
        if owner:
            fields["owner_name"] = owner.group(1).strip()
        if make:
            fields["vehicle_make"] = make.group(1).strip()
        if model:
            fields["vehicle_model"] = model.group(1).strip()
        year = re.search(r"\b(?:year|mfg(?:\.? year)?)\s*[:#-]\s*(20\d{2})\b", text, re.I)
        if year:
            fields["vehicle_year"] = int(year.group(1))
    elif doc_type in {"DRIVING_LICENSE", "DRIVING_LICENCE"}:
        number = re.search(r"\b(?:DL|licen[cs]e)(?:\s*(?:no\.?|number))?\s*[:#-]\s*([A-Z0-9/-]{8,25})", text, re.I)
        if number:
            fields["license_number"] = number.group(1).upper()
        expiry = re.search(r"(?:valid\s*(?:till|through|until)|expiry|expires?\s*on)\s*[:#-]?\s*" + DATE_RE, text, re.I)
        if expiry and (parsed := _date_iso(expiry.group(1))):
            fields["valid_until"] = parsed
        vehicle_class_match = re.search(r"(?:vehicle\s*class|class)\s*[:#-]\s*([A-Z0-9, /-]{2,30})", text, re.I)
        if vehicle_class_match:
            fields["vehicle_class"] = vehicle_class_match.group(1).strip().upper()
    elif doc_type == "REPAIR_ESTIMATE":
        items = []
        for line in text.splitlines():
            match = ITEM_RE.search(line)
            if match:
                name = match.group("name").strip()
                category, zone = _part_taxonomy(name)
                items.append({
                    "part_name": name, "zone": zone, "category": category,
                    "parts_cost": _decimal_string(match.group("parts")),
                    "labor_cost": _decimal_string(match.group("labor")),
                })
        if items:
            fields["line_items"] = items
        if total := TOTAL_RE.search(text):
            fields["quoted_total_inr"] = _decimal_string(total.group(1))
        if gst := re.search(r"GST\s*(?:@\s*\d+(?:\.\d+)?%?)?\s*[:=-]?\s*(?:INR|RS\.?|₹)?\s*([0-9][0-9,]*(?:\.\d{1,2})?)", text, re.I):
            fields["gst_as_printed_inr"] = _decimal_string(gst.group(1))
    elif doc_type == "FIR":
        fir = re.search(r"FIR\s*(?:no\.?|number)\s*[:#-]\s*([A-Z0-9/-]{3,40})", text, re.I)
        station = re.search(r"(?:police\s*station|P\.S\.)\s*[:#-]\s*([A-Za-z0-9 ._-]{2,80})", text, re.I)
        incident = re.search(r"(?:incident\s*date|date\s*of\s*incident)\s*[:#-]?\s*" + DATE_RE, text, re.I)
        if fir:
            fields["fir_number"] = fir.group(1).strip()
        if station:
            fields["police_station"] = station.group(1).strip()
        if incident and (parsed := _date_iso(incident.group(1))):
            fields["incident_date"] = parsed
    return fields


def _extract_pdf_text(content: bytes) -> tuple[str, int]:
    from pypdf import PdfReader

    pdf_document = PdfReader(io.BytesIO(content), strict=False)
    pdf_pages = list(pdf_document.pages)
    extracted_pages = [page.extract_text() or "" for page in pdf_pages]
    return "\n".join(extracted_pages), len(pdf_pages)


class HeuristicFallbackOCRProvider:
    def extract(self, *, doc_type: str, filename: str, content: bytes, mime_type: str | None = None) -> OCRResult:
        del mime_type
        extracted_text: str = ""
        page_count: int = 0
        warnings: list[str] = []
        if content.startswith(b"%PDF"):
            try:
                extracted_text, page_count = _extract_pdf_text(content)
            except Exception as exc:
                warnings.append(f"PDF text extraction unavailable ({type(exc).__name__}).")
        if not extracted_text:
            extracted_text = content.decode("utf-8", errors="ignore")
        fields = parse_document_fields(doc_type, extracted_text)
        if doc_type == "REPAIR_ESTIMATE" and "quoted_total_inr" not in fields:
            filename_amount_match = re.search(
                r"(?:INR|RS\.?|₹)[ _-]*([0-9][0-9,]*(?:\.\d{1,2})?)",
                filename,
                re.I,
            )
            if filename_amount_match:
                fields["quoted_total_inr"] = _decimal_string(filename_amount_match.group(1))
                warnings.append("Quoted total inferred from filename only; no itemized evidence was verified.")
        if not extracted_text.strip():
            warnings.append("No embedded document text found; configure Tesseract or a cloud OCR endpoint.")
        return OCRResult(
            raw_text=extracted_text[:100_000],
            structured_fields=fields,
            confidence=0.58 if extracted_text.strip() else 0.15,
            provider_name="heuristic",
            page_count=page_count,
            warnings=warnings,
        )


class LocalTesseractOCRProvider:
    def __init__(self) -> None:
        self.fallback = HeuristicFallbackOCRProvider()

    def extract(self, *, doc_type: str, filename: str, content: bytes, mime_type: str | None = None) -> OCRResult:
        existing = self.fallback.extract(doc_type=doc_type, filename=filename, content=content, mime_type=mime_type)
        if existing.raw_text.strip():
            return existing.model_copy(update={"provider_name": "local-pypdf"})
        try:
            pytesseract = importlib.import_module("pytesseract")
            from PIL import Image
            if content.startswith(b"%PDF"):
                convert_from_bytes = importlib.import_module("pdf2image").convert_from_bytes
                images = convert_from_bytes(content, first_page=1, last_page=10)
            else:
                images = [Image.open(io.BytesIO(content)).convert("RGB")]
            text = "\n".join(pytesseract.image_to_string(img) for img in images)
            return OCRResult(
                raw_text=text[:100_000], structured_fields=parse_document_fields(doc_type, text),
                confidence=0.62 if text.strip() else 0.1, provider_name="local-tesseract",
                page_count=len(images), warnings=[] if text.strip() else ["Tesseract returned no text."],
            )
        except Exception as exc:
            return existing.model_copy(update={
                "warnings": existing.warnings + [f"Tesseract unavailable ({type(exc).__name__}); heuristic result retained."]
            })


class CloudDocumentAIProvider:
    def __init__(self, api_url: str, api_key: str, *, client: Any | None = None, timeout: float = 30.0):
        self.api_url, self.api_key, self.client, self.timeout = api_url, api_key, client, timeout

    def extract(self, *, doc_type: str, filename: str, content: bytes, mime_type: str | None = None) -> OCRResult:
        import httpx
        body = {
            "document_type": doc_type, "filename": filename, "mime_type": mime_type,
            "content_base64": base64.b64encode(content).decode("ascii"),
            "instruction": "Extract fields and itemized evidence only. Do not determine policy eligibility or calculate settlement.",
            "response_schema": OCRResult.model_json_schema(),
        }
        if self.client is not None:
            response = self.client.post(self.api_url, json=body, headers={"Authorization": f"Bearer {self.api_key}"})
        else:
            response = httpx.post(self.api_url, json=body, headers={"Authorization": f"Bearer {self.api_key}"}, timeout=self.timeout)
        response.raise_for_status()
        data = response.json()
        if isinstance(data.get("data"), dict):
            data = data["data"]
        data.setdefault("provider_name", "cloud-document-ai")
        return OCRResult.model_validate(data)


class FallbackOCRProvider:
    def __init__(self, primary: OCRProvider, fallback: OCRProvider):
        self.primary, self.fallback = primary, fallback

    def extract(self, **kwargs: Any) -> OCRResult:
        try:
            return self.primary.extract(**kwargs)
        except Exception as exc:
            result = self.fallback.extract(**kwargs)
            return result.model_copy(update={
                "warnings": result.warnings + [f"Primary OCR failed ({type(exc).__name__}); fallback used."]
            })


def build_ocr_provider(settings: Any) -> OCRProvider:
    mode = str(getattr(settings, "ocr_provider", "heuristic")).lower()
    fallback = HeuristicFallbackOCRProvider()
    if mode == "local":
        return FallbackOCRProvider(LocalTesseractOCRProvider(), fallback)
    if mode == "cloud":
        url = getattr(settings, "ocr_api_url", None)
        key = getattr(settings, "ai_api_key", None) or getattr(settings, "llm_api_key", None)
        if url and key:
            return FallbackOCRProvider(CloudDocumentAIProvider(url, key), fallback)
    return fallback
