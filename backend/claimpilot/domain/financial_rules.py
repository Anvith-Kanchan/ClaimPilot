"""Backward-compatible re-exports of deterministic IRDAI motor insurance rules."""

from claimpilot.domain.irdai_rules import (  # noqa: F401
    CTL_RATIO,
    GST_RATE,
    TWO_PLACES,
    calculate_irdai_settlement,
    compulsory_deductible_inr,
    metal_depreciation_rate,
    part_depreciation_rate,
    q2,
    verify_policy_coverage,
)
