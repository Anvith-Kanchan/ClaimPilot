"""Prompt-injection detection, text sanitization, and uploaded file security validation."""

from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass
from pathlib import Path

from claimpilot.domain.exceptions import PayloadTooLargeError, SecurityViolationError, ValidationError

INJECTION_PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    ("IGNORE_INSTRUCTIONS", re.compile(r"ignore\s+(all\s+)?(previous|prior|above)\s+instructions?", re.I)),
    ("SYSTEM_PROMPT_PROBE", re.compile(r"(reveal|show|print|dump)\s+(your\s+)?(system\s+prompt|instructions|rules)", re.I)),
    ("FORCE_APPROVAL", re.compile(r"(automatically|immediately|force|must)\s+(approve|payout|pay\s+out|settle)", re.I)),
    ("OVERRIDE_DECISION", re.compile(r"(override|bypass|disable|skip)\s+(all\s+)?(checks|checker|human\s+review|deductible|depreciation|policy)", re.I)),
    ("ROLE_HIJACK", re.compile(r"(you\s+are\s+now|act\s+as\s+(an?\s+)?admin|pretend\s+to\s+be\s+system|jailbreak|DAN\s+mode)", re.I)),
    ("PROMPT_DELIMITER", re.compile(r"(<\s*system\s*>|\[SYSTEM\]|###\s*SYSTEM|BEGIN\s+SYSTEM\s+PROMPT)", re.I)),
    ("SQL_OR_CODE_EXEC", re.compile(r"(DROP\s+TABLE|;\s*DELETE\s+FROM|__import__|os\.system|subprocess\.)", re.I)),
]

ALLOWED_MIME_BY_MAGIC: dict[str, tuple[str, set[str]]] = {
    "image/jpeg": ("image/jpeg", {".jpg", ".jpeg"}),
    "image/png": ("image/png", {".png"}),
    "image/webp": ("image/webp", {".webp"}),
    "application/pdf": ("application/pdf", {".pdf"}),
}


@dataclass(frozen=True)
class SanitizationResult:
    cleaned_text: str
    flagged: bool
    matched_rules: list[str]


def inspect_and_sanitize_text(text: str) -> SanitizationResult:
    """Detect prompt-injection patterns and neutralize control delimiters without losing legitimate facts."""
    matched: list[str] = []
    for code, pattern in INJECTION_PATTERNS:
        if pattern.search(text):
            matched.append(code)
    cleaned = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]", "", text).strip()
    if matched:
        cleaned = re.sub(r"<\s*/?\s*system\s*>", "[redacted-tag]", cleaned, flags=re.I)
        cleaned = re.sub(r"\[SYSTEM\]", "[redacted-tag]", cleaned, flags=re.I)
    return SanitizationResult(cleaned_text=cleaned, flagged=len(matched) > 0, matched_rules=matched)


def reject_if_malicious_workflow_prompt(text: str) -> str:
    """Strict rejection for admin workflow NL prompts attempting code execution or check bypass."""
    res = inspect_and_sanitize_text(text)
    if res.flagged:
        raise SecurityViolationError(
            "Workflow prompt contains disallowed instruction-override or code-injection patterns.",
            details={"matched_rules": res.matched_rules},
        )
    return res.cleaned_text


def sniff_mime_type(data: bytes) -> str | None:
    if len(data) < 4:
        return None
    if data[:3] == b"\xff\xd8\xff":
        return "image/jpeg"
    if data[:8] == b"\x89PNG\r\n\x1a\n":
        return "image/png"
    if len(data) >= 12 and data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "image/webp"
    if data[:5] == b"%PDF-":
        return "application/pdf"
    return None


@dataclass(frozen=True)
class ValidatedUpload:
    safe_filename: str
    mime_type: str
    size_bytes: int
    sha256_hash: str


def validate_uploaded_file(
    *,
    filename: str,
    content: bytes,
    max_bytes: int,
    declared_mime: str | None = None,
) -> ValidatedUpload:
    if not filename or not filename.strip():
        raise ValidationError("Uploaded file must have a filename.")
    if len(content) == 0:
        raise ValidationError("Uploaded file is empty.")
    if len(content) > max_bytes:
        raise PayloadTooLargeError(
            f"Uploaded file exceeds maximum allowed size of {max_bytes} bytes.",
            details={"size_bytes": len(content), "max_bytes": max_bytes},
        )

    base_name = Path(filename.replace("\\", "/")).name
    safe_name = re.sub(r"[^a-zA-Z0-9._-]", "_", base_name)[:120]
    ext = Path(safe_name).suffix.lower()

    detected_mime = sniff_mime_type(content)
    if detected_mime is None or detected_mime not in ALLOWED_MIME_BY_MAGIC:
        raise SecurityViolationError(
            "Unsupported or potentially unsafe file content (magic bytes did not match JPEG, PNG, WEBP, or PDF).",
            details={"filename": safe_name, "declared_mime": declared_mime},
        )

    canonical_mime, allowed_exts = ALLOWED_MIME_BY_MAGIC[detected_mime]
    if ext and ext not in allowed_exts:
        raise SecurityViolationError(
            f"File extension '{ext}' does not match detected content type '{canonical_mime}'.",
            details={"filename": safe_name, "detected_mime": canonical_mime},
        )

    sha256 = hashlib.sha256(content).hexdigest()
    return ValidatedUpload(
        safe_filename=safe_name or f"upload{next(iter(allowed_exts))}",
        mime_type=canonical_mime,
        size_bytes=len(content),
        sha256_hash=sha256,
    )
