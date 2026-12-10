"""Deterministic IRDAI-aligned Indian Motor Insurance Financial Rules Engine.

CRITICAL INVARIANT:
All financial calculations and policy eligibility checks MUST execute deterministically
using exact Decimal arithmetic with ROUND_HALF_UP. LLMs never calculate payouts or issue approvals.
"""

from __future__ import annotations

from datetime import date
from decimal import Decimal, ROUND_HALF_UP
from typing import Iterable

from claimpilot.domain.enums import CoverageType, PartCategory, PolicyStatus
from claimpilot.domain.schemas import (
    DamageLineItemInput,
    PolicyVerificationOutput,
    SettlementBreakdown,
)

TWO_PLACES = Decimal("0.01")
GST_RATE = Decimal("0.18")
CTL_RATIO = Decimal("0.75")  # Constructive Total Loss threshold (75% of IDV per IRDAI)


def q2(value: Decimal) -> Decimal:
    return value.quantize(TWO_PLACES, rounding=ROUND_HALF_UP)


def compulsory_deductible_inr(engine_cc: int) -> Decimal:
    """India Motor Tariff standard compulsory deductible for private cars."""
    if engine_cc <= 1500:
        return Decimal("1000.00")
    return Decimal("2000.00")


def metal_depreciation_rate(vehicle_age_years: float | int) -> Decimal:
    """IRDAI age-based depreciation schedule for metallic parts."""
    age = float(vehicle_age_years)
    if age <= 0.5:
        return Decimal("0.00")
    if age <= 1.0:
        return Decimal("0.05")
    if age <= 2.0:
        return Decimal("0.10")
    if age <= 3.0:
        return Decimal("0.15")
    if age <= 4.0:
        return Decimal("0.25")
    if age <= 5.0:
        return Decimal("0.35")
    if age <= 10.0:
        return Decimal("0.40")
    return Decimal("0.50")


def part_depreciation_rate(
    category: PartCategory,
    vehicle_age_years: float | int,
    *,
    zero_dep_addon: bool = False,
    consumables_addon: bool = False,
) -> Decimal:
    """Return IRDAI depreciation fraction (0.00 to 1.00) for a part category."""
    if category == PartCategory.CONSUMABLE:
        return Decimal("0.00") if consumables_addon else Decimal("1.00")
    if category == PartCategory.GLASS:
        return Decimal("0.00")
    if zero_dep_addon:
        return Decimal("0.00")
    if category == PartCategory.PLASTIC_RUBBER:
        return Decimal("0.50")
    if category == PartCategory.FIBERGLASS:
        return Decimal("0.30")
    if category == PartCategory.METAL:
        return metal_depreciation_rate(vehicle_age_years)
    return Decimal("0.00")


def verify_policy_coverage(
    *,
    policy_status: str,
    coverage_type: str,
    valid_from: date,
    valid_to: date,
    incident_date: date,
    claim_is_own_damage: bool = True,
    policy_number: str = "",
    idv_amount: Decimal = Decimal("0.00"),
    zero_dep_addon: bool = False,
    consumables_addon: bool = False,
    engine_cc: int = 1200,
    voluntary_deductible: Decimal = Decimal("0.00"),
    vehicle_year: int | None = None,
) -> PolicyVerificationOutput:
    """Deterministic eligibility check against policy dates, status, and coverage type."""
    reasons: list[str] = []

    if policy_status != PolicyStatus.ACTIVE.value:
        reasons.append(f"Policy status is {policy_status}; active policy required.")
    if incident_date < valid_from or incident_date > valid_to:
        reasons.append(
            f"Incident date ({incident_date}) is outside policy validity period ({valid_from} to {valid_to})."
        )
    if claim_is_own_damage and coverage_type == CoverageType.THIRD_PARTY_ONLY.value:
        reasons.append("Third-Party Only policy does not cover Own Damage motor claims.")

    age = float(max(0, incident_date.year - vehicle_year)) if vehicle_year is not None else 0.0
    comp_ded = compulsory_deductible_inr(int(engine_cc))

    return PolicyVerificationOutput(
        eligible=len(reasons) == 0,
        reasons=reasons,
        policy_number=policy_number,
        coverage_type=coverage_type,
        idv_amount=q2(Decimal(str(idv_amount))),
        zero_dep_addon=bool(zero_dep_addon),
        consumables_addon=bool(consumables_addon),
        compulsory_deductible=q2(comp_ded),
        voluntary_deductible=q2(Decimal(str(voluntary_deductible))),
        vehicle_age_years=age,
        confidence=1.0,
    )


def calculate_irdai_settlement(
    *,
    items: Iterable[DamageLineItemInput],
    engine_cc: int,
    vehicle_year: int,
    incident_year: int,
    idv_amount: Decimal,
    zero_dep_addon: bool = False,
    consumables_addon: bool = False,
    voluntary_deductible: Decimal = Decimal("0.00"),
    eligible: bool = True,
) -> SettlementBreakdown:
    """Deterministic payout calculator following IRDAI depreciation, 18% GST, deductibles, and IDV cap."""
    age = max(0, int(incident_year) - int(vehicle_year))
    gross_parts = Decimal("0.00")
    depreciation_total = Decimal("0.00")
    covered_parts = Decimal("0.00")
    labor_total = Decimal("0.00")
    item_rows: list[dict] = []
    notes: list[str] = []

    for item in items:
        parts_cost = q2(Decimal(str(item.parts_cost)))
        labor_cost = q2(Decimal(str(item.labor_cost)))
        dep_rate = part_depreciation_rate(
            item.category,
            age,
            zero_dep_addon=zero_dep_addon,
            consumables_addon=consumables_addon,
        )
        dep_amt = q2(parts_cost * dep_rate)
        covered_part = q2(parts_cost - dep_amt)

        gross_parts += parts_cost
        depreciation_total += dep_amt
        covered_parts += covered_part
        labor_total += labor_cost

        item_rows.append(
            {
                "zone": item.zone,
                "part_name": item.part_name,
                "category": item.category.value,
                "parts_cost": str(parts_cost),
                "labor_cost": str(labor_cost),
                "depreciation_rate_pct": str(q2(dep_rate * Decimal("100"))),
                "depreciation_amount": str(dep_amt),
                "covered_parts": str(covered_part),
            }
        )

    gross_parts = q2(gross_parts)
    depreciation_total = q2(depreciation_total)
    covered_parts = q2(covered_parts)
    labor_total = q2(labor_total)

    covered_subtotal = q2(covered_parts + labor_total)
    gst_total = q2(covered_subtotal * GST_RATE)
    pre_deductible = q2(covered_subtotal + gst_total)

    comp_ded = compulsory_deductible_inr(int(engine_cc))
    vol_ded = q2(Decimal(str(voluntary_deductible)))
    idv = q2(Decimal(str(idv_amount)))

    gross_with_gst = q2((gross_parts + labor_total) * (Decimal("1.00") + GST_RATE))
    ctl = gross_with_gst > q2(idv * CTL_RATIO)

    raw_net = q2(pre_deductible - comp_ded - vol_ded)
    idv_capped = False

    if not eligible:
        net_payable = Decimal("0.00")
        notes.append("Policy ineligible: net payable set to INR 0.00 pending manual review/rejection.")
    elif raw_net <= Decimal("0.00"):
        net_payable = Decimal("0.00")
        notes.append("Assessed amount does not exceed deductibles; net insurer payout is INR 0.00.")
    elif raw_net > idv:
        net_payable = idv
        idv_capped = True
        notes.append(f"Net payable capped at policy IDV ceiling of INR {idv}.")
    else:
        net_payable = raw_net

    if ctl:
        notes.append(
            f"Gross repair estimate (INR {gross_with_gst}) exceeds 75% of IDV (INR {q2(idv * CTL_RATIO)}): "
            "Constructive Total Loss review required."
        )
    if zero_dep_addon:
        notes.append("Zero-Depreciation add-on active: 0% depreciation applied on eligible parts.")
    else:
        notes.append("Standard IRDAI age & material depreciation schedule applied.")
    if not consumables_addon:
        notes.append("Consumables excluded unless Consumables Cover add-on is active.")

    out_of_pocket = q2(max(Decimal("0.00"), gross_with_gst - net_payable))

    return SettlementBreakdown(
        gross_parts_total=gross_parts,
        depreciation_total=depreciation_total,
        covered_parts_total=covered_parts,
        labor_total=labor_total,
        gst_total=gst_total,
        compulsory_deductible=comp_ded,
        voluntary_deductible=vol_ded,
        idv_limit=idv,
        idv_capped=idv_capped,
        constructive_total_loss=ctl,
        net_payable_estimate=net_payable,
        customer_out_of_pocket=out_of_pocket,
        line_item_breakdown=item_rows,
        formula_notes=notes,
    )
