"""Evidence extraction orchestration for bounded OCR and image analysis.

All extracted data is candidate evidence. Settlement math is delegated to
claimpilot.domain.irdai_rules and no function in this module makes claim decisions.
"""
from __future__ import annotations

from datetime import date
from decimal import Decimal
from typing import Any

from claimpilot.ai.ocr_provider import build_ocr_provider
from claimpilot.ai.vision_provider import build_vision_provider, phash_distance
from claimpilot.domain.enums import DocumentType, PartCategory
from claimpilot.domain.schemas import AssessmentOutput, DamageLineItemInput, EvidenceReportOutput
from claimpilot.domain.irdai_rules import calculate_irdai_settlement


def extract_document_evidence(ctx: Any, required_docs: list[str]) -> dict[str, Any]:
    provider = build_ocr_provider(ctx.settings)
    uploaded_types: set[str] = set()
    extracted_docs: list[dict[str, Any]] = []
    warnings: list[str] = []
    mismatches: list[dict[str, Any]] = []
    expired_dl: list[dict[str, Any]] = []
    estimate_amount: str | None = None
    policy_reg = str(ctx.policy.get("vehicle_reg_no", "")).replace(" ", "").upper()

    for doc in ctx.documents:
        doc_type = str(doc.get("doc_type", ""))
        uploaded_types.add(doc_type)
        filename = str(doc.get("original_filename", ""))
        extracted = dict(doc.get("extracted_data") or {})
        confidence = float(doc.get("confidence_score") or 0.0)
        provider_name = "existing-metadata"
        raw_text = ""
        doc_warnings: list[str] = []

        if ctx.storage is not None and doc.get("storage_key"):
            try:
                raw = ctx.storage.get_bytes(str(doc["storage_key"]))
                result = provider.extract(
                    doc_type=doc_type, filename=filename, content=raw, mime_type=doc.get("mime_type")
                )
                extracted.update(result.structured_fields)
                confidence = result.confidence
                provider_name = result.provider_name
                raw_text = result.raw_text
                doc_warnings.extend(result.warnings)
                if ctx.repo is not None and hasattr(ctx.repo, "update_document_intelligence"):
                    ctx.repo.update_document_intelligence(
                        str(doc["id"]), extracted_data=extracted,
                        confidence_score=confidence,
                        validation_status="VERIFIED" if confidence >= 0.75 and not result.warnings else "FLAGGED",
                        ocr_provider=provider_name,
                    )
                if ctx.repo is not None and hasattr(ctx.repo, "append_audit"):
                    ctx.repo.append_audit(
                        claim_id=ctx.claim["id"], actor_id=None, actor_role="SYSTEM",
                        event_type="DOCUMENT_OCR_COMPLETED",
                        payload={
                            "document_id": doc.get("id"), "doc_type": doc_type,
                            "provider": provider_name, "confidence": confidence,
                            "extracted_field_names": sorted(extracted), "warnings": doc_warnings,
                        },
                        trace_id=ctx.trace_id,
                    )
            except Exception as exc:
                doc_warnings.append(f"Document extraction failed ({type(exc).__name__}).")
                if ctx.repo is not None and hasattr(ctx.repo, "append_audit"):
                    ctx.repo.append_audit(
                        claim_id=ctx.claim["id"], actor_id=None, actor_role="SYSTEM",
                        event_type="DOCUMENT_OCR_FAILED",
                        payload={"document_id": doc.get("id"), "doc_type": doc_type, "error": type(exc).__name__},
                        trace_id=ctx.trace_id,
                    )

        if doc_type == DocumentType.RC.value:
            observed_reg = str(extracted.get("vehicle_reg_no", "")).replace(" ", "").upper()
            if policy_reg and observed_reg and policy_reg != observed_reg:
                mismatch = {
                    "document_id": doc.get("id"),
                    "policy_registration": policy_reg,
                    "document_registration": observed_reg,
                }
                mismatches.append(mismatch)
                doc_warnings.append("RC registration does not match policy vehicle.")
        elif doc_type in (DocumentType.DRIVING_LICENSE.value, "DRIVING_LICENCE"):
            valid_until = extracted.get("valid_until")
            if valid_until:
                try:
                    expiry = date.fromisoformat(str(valid_until)[:10])
                    incident = date.fromisoformat(str(ctx.claim["incident_date"])[:10])
                    if expiry < incident:
                        expired_dl.append({"document_id": doc.get("id"), "valid_until": expiry.isoformat()})
                        doc_warnings.append("Driving licence was expired on the incident date.")
                except ValueError:
                    doc_warnings.append("Driving licence expiry date could not be parsed.")
            extracted.setdefault("dl_status", "NOT_VERIFIED")
        elif doc_type == DocumentType.REPAIR_ESTIMATE.value:
            if extracted.get("quoted_total_inr") is not None:
                # A quoted total is retained for display only. It is not apportioned
                # or used as a payout input unless an itemized invoice is supplied.
                estimate_amount = str(extracted["quoted_total_inr"])

        warnings.extend(doc_warnings)
        extracted_docs.append({
            "document_id": doc.get("id"), "doc_type": doc_type,
            "original_filename": filename, "extracted_fields": extracted,
            "raw_text": raw_text[:20000], "provider": provider_name,
            "confidence": confidence if confidence > 0 else 0.15,
            "warnings": doc_warnings,
        })

    missing = [item for item in required_docs if item not in uploaded_types]
    if missing:
        warnings.append(f"Missing required documents: {', '.join(missing)}")
    # The workflow-stage confidence measures completeness/routing readiness. Raw OCR
    # confidence remains attached to each document. A doc with no extractable fields
    # must not masquerade as high-confidence extraction, nor force a false workflow
    # LOW_CONFIDENCE flag for an otherwise fully completed deterministic check.
    confidences = [
        item["confidence"] for item in extracted_docs
        if item["confidence"] > 0 and item["extracted_fields"]
    ]
    confidence = min(confidences) if confidences else (0.90 if not missing else 0.85)
    return {
        "required_docs": required_docs,
        "uploaded_doc_types": sorted(uploaded_types),
        "missing_docs": missing,
        "documents_extracted": extracted_docs,
        "repair_estimate_amount": estimate_amount,
        "policy_mismatches": mismatches,
        "expired_dl_documents": expired_dl,
        "warnings": warnings,
        "confidence": round(confidence, 2),
    }


def analyze_photo_evidence(ctx: Any) -> dict[str, Any]:
    provider = build_vision_provider(ctx.settings)
    photos = [doc for doc in ctx.documents if doc.get("doc_type") == DocumentType.DAMAGE_PHOTO.value]
    claimed_zones = list(ctx.step_outputs.get("intake", {}).get("detected_zones")
                         or ctx.claim.get("damaged_zones") or [])
    seen_hashes: dict[str, str] = {}
    seen_phashes: dict[str, str] = {}
    exact_matches: list[dict[str, Any]] = []
    near_matches: list[dict[str, Any]] = []
    covered_zones: set[str] = set()
    vision_zones: set[str] = set()
    low_quality: list[str] = []
    notes: list[str] = []

    for photo in photos:
        photo_id = str(photo.get("id", ""))
        if photo.get("damage_zone"):
            covered_zones.add(str(photo["damage_zone"]))
        sha = str(photo.get("sha256_hash", ""))
        if sha:
            if sha in seen_hashes:
                exact_matches.append({
                    "type": "within_claim", "document_id": photo_id,
                    "matched_document_id": seen_hashes[sha], "sha256_hash": sha,
                })
            else:
                seen_hashes[sha] = photo_id
            if ctx.repo is not None and hasattr(ctx.repo, "find_documents_by_hash"):
                for previous in ctx.repo.find_documents_by_hash(sha, exclude_claim_id=ctx.claim.get("id")):
                    exact_matches.append({
                        "type": "cross_claim", "document_id": photo_id,
                        "matched_claim_id": previous.get("claim_id"),
                        "matched_document_id": previous.get("id"), "sha256_hash": sha,
                    })

        result = None
        if ctx.storage is not None and photo.get("storage_key"):
            try:
                content = ctx.storage.get_bytes(str(photo["storage_key"]))
                result = provider.analyze(content=content, mime_type=photo.get("mime_type"))
            except Exception as exc:
                notes.append(f"Vision analysis failed for {photo_id} ({type(exc).__name__}).")
        if result is None:
            from claimpilot.ai.vision_provider import VisionDamageResult
            result = VisionDamageResult(
                provider_name="not-configured",
                warnings=["Image bytes were not available to the vision provider."],
            )
        phash = result.perceptual_hash
        if phash:
            if phash in seen_phashes:
                near_matches.append({
                    "type": "within_claim", "document_id": photo_id,
                    "matched_document_id": seen_phashes[phash], "hamming_distance": 0,
                })
            else:
                seen_phashes[phash] = photo_id
            if ctx.repo is not None and hasattr(ctx.repo, "list_documents_with_phash"):
                for previous in ctx.repo.list_documents_with_phash(exclude_claim_id=ctx.claim.get("id")):
                    distance = phash_distance(phash, previous.get("phash"))
                    if distance is not None and distance <= 6:
                        near_matches.append({
                            "type": "cross_claim", "document_id": photo_id,
                            "matched_claim_id": previous.get("claim_id"),
                            "matched_document_id": previous.get("id"),
                            "hamming_distance": distance,
                        })
        if result.image_quality_score < 0.55:
            low_quality.append(photo_id)
        vision_zones.update(result.detected_zones)
        notes.extend(result.warnings)
        if ctx.repo is not None and hasattr(ctx.repo, "update_document_intelligence"):
            ctx.repo.update_document_intelligence(
                photo_id,
                extracted_data=photo.get("extracted_data") or {},
                confidence_score=result.confidence,
                validation_status="FLAGGED" if result.image_quality_score < 0.55 else "VERIFIED",
                phash=phash,
                vision_analysis=result.model_dump(mode="json"),
            )
        if ctx.repo is not None and hasattr(ctx.repo, "append_audit"):
            ctx.repo.append_audit(
                claim_id=ctx.claim["id"], actor_id=None, actor_role="SYSTEM",
                event_type="VISION_ANALYSIS_COMPLETED",
                payload={
                    "document_id": photo_id, "provider": result.provider_name,
                    "confidence": result.confidence,
                    "image_quality_score": result.image_quality_score,
                    "perceptual_hash": phash,
                    "detected_zones": result.detected_zones,
                    "warnings": result.warnings,
                },
                trace_id=ctx.trace_id,
            )

    discrepancies = [zone for zone in claimed_zones if zone not in vision_zones] if vision_zones else []
    missing_photos = [zone for zone in claimed_zones if zone not in covered_zones] if photos else claimed_zones
    exact = bool(exact_matches)
    near = bool(near_matches)
    if exact:
        notes.append(f"Exact duplicate evidence detected ({len(exact_matches)} match(es)).")
    if near:
        notes.append(f"Perceptual near-duplicate evidence detected ({len(near_matches)} match(es)).")
    if not photos:
        notes.append("No damage photographs uploaded yet.")
    confidence = 0.4 if exact or near else (0.5 if low_quality else (0.9 if photos else 0.76))
    report = EvidenceReportOutput(
        total_photos=len(photos),
        unique_photos=len(seen_hashes),
        duplicate_count=len(exact_matches),
        duplicate_hash_detected=exact,
        duplicate_matches=exact_matches,
        covered_zones=sorted(covered_zones),
        missing_zone_photos=missing_photos,
        evidence_complete=bool(photos) and not exact and not near and not low_quality,
        confidence=confidence,
        notes=notes,
        near_duplicate_photo_detected=near,
        near_duplicate_count=len(near_matches),
        near_duplicate_matches=near_matches,
        vision_detected_zones=sorted(vision_zones),
        claim_zone_discrepancies=discrepancies,
        low_quality_document_ids=low_quality,
    )
    return report.model_dump(mode="json")


def assess_claim_damage(ctx: Any) -> dict[str, Any]:
    from claimpilot.agents.tools import ZONE_REPAIR_CATALOG

    doc_check = ctx.step_outputs.get("doc_extraction", {})
    evidence = ctx.step_outputs.get("evidence", {})
    intake = ctx.step_outputs.get("intake", {})
    line_items: list[DamageLineItemInput] = []
    warnings: list[str] = []
    for doc in doc_check.get("documents_extracted", []):
        fields = doc.get("extracted_fields") or {}
        for item in fields.get("line_items", []):
            try:
                line_items.append(DamageLineItemInput(
                    zone=str(item.get("zone", "general")),
                    part_name=str(item["part_name"]),
                    category=PartCategory(str(item["category"])),
                    parts_cost=Decimal(str(item["parts_cost"])),
                    labor_cost=Decimal(str(item.get("labor_cost", "0"))),
                ))
            except Exception:
                warnings.append(f"Unvalidated itemized estimate line in document {doc.get('document_id')}.")
    source = "repair_estimate" if line_items else "zone_benchmark"
    if not line_items:
        if doc_check.get("repair_estimate_amount") is not None:
            warnings.append("Quoted total found without itemized parts/labour; it was not split or used as a settlement input.")
        zones = list(evidence.get("vision_detected_zones") or intake.get("detected_zones")
                     or ctx.claim.get("damaged_zones") or ["front_bumper"])
        for zone in zones:
            name, category, parts, labor = ZONE_REPAIR_CATALOG.get(
                zone, (f"{zone.replace('_', ' ').title()} Repair", PartCategory.METAL,
                       Decimal("12000.00"), Decimal("3000.00"))
            )
            line_items.append(DamageLineItemInput(
                zone=zone, part_name=name, category=category,
                parts_cost=parts, labor_cost=labor,
            ))
    policy = ctx.policy
    eligible = bool(ctx.step_outputs.get("policy_check", {}).get("eligible", True))
    settlement = calculate_irdai_settlement(
        items=line_items,
        engine_cc=int(policy["engine_cc"]),
        vehicle_year=int(policy["vehicle_year"]),
        incident_year=int(str(ctx.claim["incident_date"])[:4]),
        idv_amount=Decimal(str(policy["idv_amount"])),
        zero_dep_addon=bool(policy.get("zero_dep_addon", False)),
        consumables_addon=bool(policy.get("consumables_addon", False)),
        voluntary_deductible=Decimal(str(policy.get("voluntary_deductible", "0.00"))),
        eligible=eligible,
    )
    return AssessmentOutput(
        source=source,
        line_items=line_items,
        settlement=settlement,
        confidence=0.9 if source == "repair_estimate" else 0.82,
        warnings=warnings,
    ).model_dump(mode="json")
