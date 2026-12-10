"""Idempotent demo seed data for Indian Motor Insurance ClaimPilot."""

from __future__ import annotations

from decimal import Decimal
from typing import Any

from claimpilot.domain.enums import CoverageType, PolicyStatus, UserRole
from claimpilot.infrastructure.repository import ClaimPilotRepository
from claimpilot.security.auth import hash_password
from claimpilot.workflows.compiler import default_workflow_spec

DEMO_USERS: list[dict[str, Any]] = [
    {
        "id": "usr_customer_arjun",
        "email": "arjun.mehta@example.in",
        "full_name": "Arjun Mehta",
        "phone": "+91-9876543210",
        "password": "Customer@123",
        "role": UserRole.CUSTOMER.value,
        "preferred_language": "en",
    },
    {
        "id": "usr_customer_meera",
        "email": "meera.iyer@example.in",
        "full_name": "Meera Iyer",
        "phone": "+91-9811122233",
        "password": "Customer@123",
        "role": UserRole.CUSTOMER.value,
        "preferred_language": "hi",
    },
    {
        "id": "usr_handler_priya",
        "email": "priya.sharma@claimpilot.in",
        "full_name": "Priya Sharma",
        "phone": "+91-9820011223",
        "password": "Handler@123",
        "role": UserRole.HANDLER.value,
        "preferred_language": "en",
    },
    {
        "id": "usr_admin_vikram",
        "email": "vikram.rao@claimpilot.in",
        "full_name": "Vikram Rao",
        "phone": "+91-9845099887",
        "password": "Admin@123",
        "role": UserRole.ADMIN.value,
        "preferred_language": "en",
    },
]

DEMO_POLICIES: list[dict[str, Any]] = [
    {
        "id": "pol_comp_zerodep_01",
        "policy_number": "IND-MOT-2026-00101",
        "user_id": "usr_customer_arjun",
        "vehicle_reg_no": "KA01MJ4821",
        "vehicle_make": "Hyundai",
        "vehicle_model": "Creta SX(O)",
        "vehicle_year": 2024,
        "engine_cc": 1497,
        "chassis_no": "MALC381CLRM482101",
        "coverage_type": CoverageType.COMPREHENSIVE.value,
        "idv_amount": "1200000.00",
        "zero_dep_addon": True,
        "consumables_addon": True,
        "voluntary_deductible": "0.00",
        "ncb_percent": 20,
        "status": PolicyStatus.ACTIVE.value,
        "valid_from": "2025-04-01",
        "valid_to": "2027-03-31",
    },
    {
        "id": "pol_comp_std_02",
        "policy_number": "IND-MOT-2026-00102",
        "user_id": "usr_customer_arjun",
        "vehicle_reg_no": "MH12DE7742",
        "vehicle_make": "Maruti Suzuki",
        "vehicle_model": "Baleno Alpha",
        "vehicle_year": 2021,
        "engine_cc": 1197,
        "chassis_no": "MA3EWB22SMM774202",
        "coverage_type": CoverageType.COMPREHENSIVE.value,
        "idv_amount": "550000.00",
        "zero_dep_addon": False,
        "consumables_addon": False,
        "voluntary_deductible": "2500.00",
        "ncb_percent": 25,
        "status": PolicyStatus.ACTIVE.value,
        "valid_from": "2025-04-01",
        "valid_to": "2027-03-31",
    },
    {
        "id": "pol_tp_only_03",
        "policy_number": "IND-MOT-2026-00103",
        "user_id": "usr_customer_arjun",
        "vehicle_reg_no": "DL08CA9090",
        "vehicle_make": "Honda",
        "vehicle_model": "City VX",
        "vehicle_year": 2019,
        "engine_cc": 1498,
        "chassis_no": "MAKGM652KKN909003",
        "coverage_type": CoverageType.THIRD_PARTY_ONLY.value,
        "idv_amount": "600000.00",
        "zero_dep_addon": False,
        "consumables_addon": False,
        "voluntary_deductible": "0.00",
        "ncb_percent": 0,
        "status": PolicyStatus.ACTIVE.value,
        "valid_from": "2025-04-01",
        "valid_to": "2027-03-31",
    },
    {
        "id": "pol_meera_04",
        "policy_number": "IND-MOT-2026-00204",
        "user_id": "usr_customer_meera",
        "vehicle_reg_no": "UP16BK3319",
        "vehicle_make": "Tata",
        "vehicle_model": "Nexon XZ+",
        "vehicle_year": 2023,
        "engine_cc": 1199,
        "chassis_no": "MAT627144NPK33194",
        "coverage_type": CoverageType.COMPREHENSIVE.value,
        "idv_amount": "900000.00",
        "zero_dep_addon": True,
        "consumables_addon": False,
        "voluntary_deductible": "0.00",
        "ncb_percent": 20,
        "status": PolicyStatus.ACTIVE.value,
        "valid_from": "2025-04-01",
        "valid_to": "2027-03-31",
    },
]


def seed_demo_data(repo: ClaimPilotRepository, manual_review_threshold_inr: Decimal = Decimal("50000")) -> None:
    for u in DEMO_USERS:
        if not repo.get_user_by_email(u["email"]):
            repo.create_user(
                user_id=u["id"],
                email=u["email"],
                full_name=u["full_name"],
                phone=u["phone"],
                password_hash=hash_password(u["password"]),
                role=u["role"],
                preferred_language=u["preferred_language"],
            )

    for p in DEMO_POLICIES:
        if not repo.get_policy(p["id"]):
            repo.create_policy(p)

    if not repo.get_active_workflow():
        spec = default_workflow_spec(manual_review_threshold_inr=manual_review_threshold_inr)
        repo.create_workflow(
            workflow_id="wf_default_motor_v1",
            name="indian_motor_accident_default",
            description_nl=(
                "Run bilingual intake, then run policy verification, document extraction, and photo evidence "
                "analysis in parallel, calculate deterministic IRDAI settlement, route claims above INR 50,000 "
                "to high-value human review, run independent maker-checker audit, and notify customer."
            ),
            spec=spec.model_dump(mode="json"),
            created_by="usr_admin_vikram",
            activate=True,
        )
