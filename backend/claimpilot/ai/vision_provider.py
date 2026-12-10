"""Image quality and perceptual similarity providers; local mode does not claim damage recognition."""
from __future__ import annotations

import base64
import io
from typing import Any, Protocol

from pydantic import BaseModel, ConfigDict, Field


class VisionDamageResult(BaseModel):
    model_config = ConfigDict(extra="forbid")
    detected_zones: list[str] = Field(default_factory=list)
    severity: str = "unknown"
    damaged_parts: list[str] = Field(default_factory=list)
    image_quality_score: float = Field(default=0.0, ge=0.0, le=1.0)
    tamper_signals: list[str] = Field(default_factory=list)
    perceptual_hash: str | None = None
    confidence: float = Field(default=0.0, ge=0.0, le=1.0)
    provider_name: str
    warnings: list[str] = Field(default_factory=list)


class VisionProvider(Protocol):
    def analyze(self, *, content: bytes, mime_type: str | None = None) -> VisionDamageResult: ...


class LocalImageAnalysisProvider:
    def analyze(self, *, content: bytes, mime_type: str | None = None) -> VisionDamageResult:
        del mime_type
        try:
            from PIL import Image, ImageFilter, ImageStat
            import imagehash
            image = Image.open(io.BytesIO(content))
            image.verify()
            image = Image.open(io.BytesIO(content)).convert("RGB")
            width, height = image.size
            if width < 128 or height < 128:
                return VisionDamageResult(
                    image_quality_score=0.2, confidence=0.2, provider_name="local-image-analysis",
                    warnings=["Image dimensions are too small for useful inspection."],
                )
            gray = image.convert("L")
            brightness = float(ImageStat.Stat(gray).mean[0])
            edges = float(ImageStat.Stat(gray.filter(ImageFilter.FIND_EDGES)).var[0])
            brightness_score = max(0.0, 1.0 - abs(brightness - 128.0) / 180.0)
            detail_score = min(1.0, edges / 500.0)
            score = max(0.0, min(1.0, 0.55 * brightness_score + 0.45 * detail_score))
            warnings = []
            if brightness < 18 or brightness > 244:
                warnings.append("Image exposure is outside the recommended range.")
            if edges < 3:
                warnings.append("Image may be blurred or contain insufficient detail.")
            return VisionDamageResult(
                image_quality_score=score,
                perceptual_hash=str(imagehash.phash(image)),
                confidence=0.65, provider_name="local-image-analysis", warnings=warnings,
            )
        except Exception as exc:
            return VisionDamageResult(
                image_quality_score=0.0, confidence=0.0, provider_name="local-image-analysis",
                tamper_signals=["image_decode_failed"],
                warnings=[f"Image could not be decoded ({type(exc).__name__})."],
            )


class MultimodalVisionProvider:
    def __init__(self, api_url: str, api_key: str, *, client: Any | None = None, timeout: float = 45.0):
        self.api_url, self.api_key, self.client, self.timeout = api_url, api_key, client, timeout

    def analyze(self, *, content: bytes, mime_type: str | None = None) -> VisionDamageResult:
        import httpx
        body = {
            "mime_type": mime_type,
            "image_base64": base64.b64encode(content).decode("ascii"),
            "instruction": "Describe visible vehicle damage zones/parts and photo quality only. Never infer policy eligibility or calculate money.",
            "response_schema": VisionDamageResult.model_json_schema(),
        }
        if self.client is not None:
            response = self.client.post(self.api_url, json=body, headers={"Authorization": f"Bearer {self.api_key}"})
        else:
            response = httpx.post(self.api_url, json=body, headers={"Authorization": f"Bearer {self.api_key}"}, timeout=self.timeout)
        response.raise_for_status()
        data = response.json()
        if isinstance(data.get("data"), dict):
            data = data["data"]
        data.setdefault("provider_name", "multimodal-vision")
        return VisionDamageResult.model_validate(data)


class FallbackVisionProvider:
    def __init__(self, primary: VisionProvider, fallback: VisionProvider):
        self.primary, self.fallback = primary, fallback

    def analyze(self, **kwargs: Any) -> VisionDamageResult:
        try:
            return self.primary.analyze(**kwargs)
        except Exception as exc:
            result = self.fallback.analyze(**kwargs)
            return result.model_copy(update={
                "warnings": result.warnings + [f"Primary vision failed ({type(exc).__name__}); local analysis used."]
            })


def build_vision_provider(settings: Any) -> VisionProvider:
    mode = str(getattr(settings, "vision_provider", "local")).lower()
    fallback = LocalImageAnalysisProvider()
    if mode == "cloud":
        url = getattr(settings, "vision_api_url", None)
        key = getattr(settings, "ai_api_key", None) or getattr(settings, "llm_api_key", None)
        if url and key:
            return FallbackVisionProvider(MultimodalVisionProvider(url, key), fallback)
    return fallback


def phash_distance(left: str | None, right: str | None) -> int | None:
    if not left or not right or len(left) != len(right):
        return None
    try:
        return (int(left, 16) ^ int(right, 16)).bit_count()
    except ValueError:
        return None
