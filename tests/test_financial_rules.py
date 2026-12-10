"""Deterministic unit tests for IRDAI Indian Motor Insurance settlement rules."""

from __future__ import annotations

from datetime import date
from decimal import Decimal

import pytest

from claimpilot.domain.enums import CoverageType, PartCategory, PolicyStatus
from claimpilot.domain.irdai_rules import (
    calculate_irdai_settlement,
    compulsory_deductible_inr,
    metal_depreciation_rate,
    part_depreciation_rate,
    verify_policy_coverage,
)
from claimpilot.domain.schemas import DamageLineItemInput


def test_compulsory_deductible_engine_cc_tiers():
    assert compulsory_deductible_inr(1197) == Decimal("1000.00")
    assert compulsory_deductible_inr(1500) == Decimal("1000.00")
    assert compulsory_deductible_inr(1501) == Decimal("2000.00")
    assert compulsory_deductible_inr(1998) == Decimal("2000.00")


@pytest.mark.parametrize(
    ("age", "expected"),
    [
        (0, Decimal("0.00")),
        (1, Decimal("0.05")),
        (2, Decimal("0.10")),
        (3, Decimal("0.15")),
        (4, Decimal("0.25")),
        (5, Decimal("0.35")),
        (8, Decimal("0.40")),
        (12, Decimal("0.50")),
    ],
)
def test_metal_depreciation_age_slabs(age: int, expected: Decimal):
    assert metal_depreciation_rate(age) == expected


def test_part_depreciation_with_and_without_zero_dep():
    assert part_depreciation_rate(PartCategory.PLASTIC_RUBBER, 2, zero_dep_addon=False) == Decimal("0.50")
    assert part_depreciation_rate(PartCategory.PLASTIC_RUBBER, 2, zero_dep_addon=True) == Decimal("0.00")
    assert part_depreciation_rate(PartCategory.FIBERGLASS, 4, zero_dep_addon=False) == Decimal("0.30")
    assert part_depreciation_rate(PartCategory.GLASS, 6, zero_dep_addon=False) == Decimal("0.00")
    assert part_depreciation_rate(PartCategory.CONSUMABLE, 1, zero_dep_addon=False) == Decimal("1.00")
    assert part_depreciation_rate(PartCategory.CONSUMABLE, 1, zero_dep_addon=False, consumables_addon=True) == Decimal("0.00")


def test_policy_verification_rejects_expired_and_third_party_only():
    res_tp = verify_policy_coverage(
        policy_status=PolicyStatus.ACTIVE.value,
        coverage_type=CoverageType.THIRD_PARTY_ONLY.value,
        valid_from=date(2025, 4, 1),
        valid_to=date(2027, 3, 31),
        incident_date=date(2026, 6, 15),
    )
    assert res_tp.eligible is False
    assert any("Third-Party Only" in r for r in res_tp.reasons)

    res_out = verify_policy_coverage(
        policy_status=PolicyStatus.ACTIVE.value,
        coverage_type=CoverageType.COMPREHENSIVE.value,
        valid_from=date(2025, 4, 1),
        valid_to=date(2026, 3, 31),
        incident_date=date(2026, 6, 15),
    )
    assert res_out.eligible is False
    assert any("outside policy validity" in r for r in res_out.reasons)


def test_irdai_settlement_standard_comprehensive_exact_math():
    items = [
        DamageLineItemInput(
            zone="front_bumper",
            part_name="Front Bumper Assembly",
            category=PartCategory.PLASTIC_RUBBER,
            parts_cost=Decimal("10000.00"),
            labor_cost=Decimal("2000.00"),
        ),
        DamageLineItemInput(
            zone="windshield",
            part_name="Front Windshield",
            category=PartCategory.GLASS,
            parts_cost=Decimal("8000.00"),
            labor_cost=Decimal("1000.00"),
        ),
    ]
    bd = calculate_irdai_settlement(
        items=items,
        engine_cc=1197,
        vehicle_year=2022,
        incident_year=2026,
        idv_amount=Decimal("550000.00"),
        zero_dep_addon=False,
        consumables_addon=False,
        voluntary_deductible=Decimal("2500.00"),
    )
    # Bumper: 10000 * 0.50 dep = 5000 covered; Windshield: 8000 * 0 dep = 8000 covered
    # Covered parts = 13000; Labor = 3000; Subtotal = 16000; GST 18% = 2880; Pre-ded = 18880
    # Compulsory ded = 1000; Voluntary ded = 2500 -> Net payable = 15380.00
    assert bd.gross_parts_total == Decimal("18000.00")
    assert bd.depreciation_total == Decimal("5000.00")
    assert bd.covered_parts_total == Decimal("13000.00")
    assert bd.labor_total == Decimal("3000.00")
    assert bd.gst_total == Decimal("2880.00")
    assert bd.compulsory_deductible == Decimal("1000.00")
    assert bd.voluntary_deductible == Decimal("2500.00")
    assert bd.net_payable_estimate == Decimal("15380.00")
    assert bd.idv_capped is False


def test_irdai_settlement_zero_dep_and_idv_cap():
    items = [
        DamageLineItemInput(
            zone="engine_bay",
            part_name="Engine Assembly",
            category=PartCategory.METAL,
            parts_cost=Decimal("400000.00"),
            labor_cost=Decimal("50000.00"),
        )
    ]
    bd = calculate_irdai_settlement(
        items=items,
        engine_cc=1600,
        vehicle_year=2020,
        incident_year=2026,
        idv_amount=Decimal("250000.00"),
        zero_dep_addon=True,
        consumables_addon=True,
        voluntary_deductible=Decimal("0.00"),
    )
    assert bd.depreciation_total == Decimal("0.00")
    assert bd.compulsory_deductible == Decimal("2000.00")
    assert bd.idv_capped is True
    assert bd.net_payable_estimate == Decimal("250000.00")
