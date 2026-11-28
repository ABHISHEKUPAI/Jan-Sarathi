"""Tests for RBAC guards, official login, seeding, and submission persistence."""

import uuid

import jwt
from fastapi import Depends
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.main import app
from app.modules.admin.seed_data import seed_official_accounts
from app.modules.auth.dependencies import require_authority_admin, require_official
from app.modules.auth.models import User, UserRole
from app.modules.complaints.models import Complaint, ComplaintEvent, ComplaintStatus
from tests.test_vision_api import create_synthetic_image


def test_public_register_always_citizen_and_rejects_role_override(
    client: TestClient, test_engine
):
    # Extra field 'role' is forbidden by extra='forbid'
    bad_res = client.post(
        "/api/v1/auth/register",
        json={
            "full_name": "Sneaky User",
            "email": "sneaky@example.com",
            "password": "StrongPassword123",
            "role": "authority_admin",
        },
    )
    assert bad_res.status_code == 422

    ok_res = client.post(
        "/api/v1/auth/register",
        json={
            "full_name": "Honest Citizen",
            "email": "citizen_rbac@example.com",
            "password": "StrongPassword123",
        },
    )
    assert ok_res.status_code == 201
    data = ok_res.json()
    assert data["role"] == "citizen"
    assert data["authority_id"] is None
    assert data["jurisdiction_id"] is None


def test_official_login_enforces_roles_and_jwt_claims(
    client: TestClient, test_engine
):
    with Session(test_engine) as db:
        seed_official_accounts(db)

    # Register a citizen
    client.post(
        "/api/v1/auth/register",
        json={
            "full_name": "Regular Citizen",
            "email": "citizen_only@example.com",
            "password": "StrongPassword123",
        },
    )

    # Citizen cannot log into official portal
    citizen_admin_login = client.post(
        "/api/v1/admin/auth/login",
        json={
            "email": "citizen_only@example.com",
            "password": "StrongPassword123",
        },
    )
    assert citizen_admin_login.status_code == 403
    assert "Government official credentials required" in citizen_admin_login.json()["detail"]

    # Official succeeds
    official_login = client.post(
        "/api/v1/admin/auth/login",
        json={
            "email": "je.lighting.mansarovar@jaipurmc.gov.in",
            "password": "Official@JMC2026",
        },
    )
    assert official_login.status_code == 200
    official_data = official_login.json()
    assert official_data["role"] == "official"
    decoded_off = jwt.decode(
        official_data["access_token"],
        settings.secret_key,
        algorithms=[settings.algorithm],
    )
    assert decoded_off["role"] == "official"

    # Main authority succeeds
    admin_login = client.post(
        "/api/v1/admin/auth/login",
        json={
            "email": "commissioner@jaipurmc.gov.in",
            "password": "Commissioner@JMC2026",
        },
    )
    assert admin_login.status_code == 200
    assert admin_login.json()["role"] == "authority_admin"

    # Wrong password returns 401
    wrong_pwd = client.post(
        "/api/v1/admin/auth/login",
        json={
            "email": "commissioner@jaipurmc.gov.in",
            "password": "WrongPassword",
        },
    )
    assert wrong_pwd.status_code == 401

    # Inactive official returns 403
    with Session(test_engine) as db:
        off = db.scalar(
            select(User).where(User.email == "je.lighting.mansarovar@jaipurmc.gov.in")
        )
        assert off is not None
        off.is_active = False
        db.commit()

    inactive_res = client.post(
        "/api/v1/admin/auth/login",
        json={
            "email": "je.lighting.mansarovar@jaipurmc.gov.in",
            "password": "Official@JMC2026",
        },
    )
    assert inactive_res.status_code == 403


def test_rbac_dependencies_guard_official_and_authority_routes(
    client: TestClient, auth_headers: dict, test_engine
):
    with Session(test_engine) as db:
        seed_official_accounts(db)

    @app.get("/api/v1/_test_official_only")
    def _test_official(user: User = Depends(require_official)):
        return {"role": user.role.value}

    @app.get("/api/v1/_test_authority_only")
    def _test_authority(user: User = Depends(require_authority_admin)):
        return {"role": user.role.value}

    try:
        off_token = client.post(
            "/api/v1/admin/auth/login",
            json={
                "email": "je.lighting.mansarovar@jaipurmc.gov.in",
                "password": "Official@JMC2026",
            },
        ).json()["access_token"]
        off_headers = {"Authorization": f"Bearer {off_token}"}

        admin_token = client.post(
            "/api/v1/admin/auth/login",
            json={
                "email": "commissioner@jaipurmc.gov.in",
                "password": "Commissioner@JMC2026",
            },
        ).json()["access_token"]
        admin_headers = {"Authorization": f"Bearer {admin_token}"}

        # Citizen blocked from both
        assert client.get("/api/v1/_test_official_only", headers=auth_headers).status_code == 403
        assert client.get("/api/v1/_test_authority_only", headers=auth_headers).status_code == 403

        # Official allowed on official route, blocked on main authority route
        assert client.get("/api/v1/_test_official_only", headers=off_headers).status_code == 200
        assert client.get("/api/v1/_test_authority_only", headers=off_headers).status_code == 403

        # Main authority allowed on both
        assert client.get("/api/v1/_test_official_only", headers=admin_headers).status_code == 200
        assert client.get("/api/v1/_test_authority_only", headers=admin_headers).status_code == 200
    finally:
        app.router.routes = [
            r
            for r in app.router.routes
            if getattr(r, "path", None)
            not in ("/api/v1/_test_official_only", "/api/v1/_test_authority_only")
        ]


def test_seed_official_accounts_idempotent(test_engine):
    with Session(test_engine) as db:
        first = seed_official_accounts(db)
        second = seed_official_accounts(db)
        assert len(first) == len(second) == 6
        officials = db.scalars(
            select(User).where(User.role != UserRole.CITIZEN)
        ).all()
        assert len(officials) == 6


def test_langgraph_approval_persists_routing_sla_owner_and_evidence(
    client: TestClient, auth_headers: dict, test_engine
):
    with Session(test_engine) as db:
        seed_official_accounts(db)

    case_id = client.post(
        "/api/v1/cases",
        headers=auth_headers,
        json={"title": "Lighting Persistence Case", "service_type": "grievance"},
    ).json()["id"]

    chat_res = client.post(
        f"/api/v1/cases/{case_id}/chat",
        headers=auth_headers,
        json={
            "message": "Streetlight broken near Sector 4 Mansarovar Ward 24",
            "language": "en",
        },
    )
    assert chat_res.status_code == 200

    # Attach verified streetlight photo
    light_bytes = create_synthetic_image(kind="streetlight_pole")
    ev_res = client.post(
        f"/api/v1/cases/{case_id}/evidence",
        headers=auth_headers,
        files={"image_file": ("pole.jpg", light_bytes, "image/jpeg")},
    )
    assert ev_res.status_code == 200

    with Session(test_engine) as db:
        comp = db.scalar(select(Complaint).where(Complaint.case_id == uuid.UUID(case_id)))
        assert comp is not None
        assert comp.payload_checksum_sha256 is not None
        checksum = comp.payload_checksum_sha256

    approve_res = client.post(
        f"/api/v1/cases/{case_id}/approve",
        headers=auth_headers,
        json={"payload_checksum_sha256": checksum, "notes": "Confirmed"},
    )
    assert approve_res.status_code == 200

    with Session(test_engine) as db:
        comp = db.scalar(select(Complaint).where(Complaint.case_id == uuid.UUID(case_id)))
        assert comp is not None
        assert comp.status == ComplaintStatus.SUBMITTED
        assert comp.authority_id is not None
        assert comp.channel_id is not None
        assert comp.jurisdiction_id is not None
        assert comp.expected_completion_date is not None
        assert comp.assigned_official_id is not None
        assert comp.assigned_at is not None
        assert comp.has_evidence is True
        assert comp.evidence_verified is True
        assert comp.evidence_confidence is not None and comp.evidence_confidence > 0

        official = db.get(User, comp.assigned_official_id)
        assert official is not None
        assert official.email == "je.lighting.mansarovar@jaipurmc.gov.in"

        events = db.scalars(
            select(ComplaintEvent).where(ComplaintEvent.complaint_id == comp.id)
        ).all()
        assert any(e.event_type == "submitted" for e in events)


def test_remind_works_for_acknowledged_or_in_progress_grievance(
    client: TestClient, auth_headers: dict, test_engine
):
    with Session(test_engine) as db:
        seed_official_accounts(db)

    case_id = client.post(
        "/api/v1/cases",
        headers=auth_headers,
        json={"title": "Stalled Sanitation Case", "service_type": "grievance"},
    ).json()["id"]

    chat_res = client.post(
        f"/api/v1/cases/{case_id}/chat",
        headers=auth_headers,
        json={
            "message": "Garbage pile-up in Civil Lines Ward 42 for 4 days",
            "language": "en",
        },
    )
    complaint_id = chat_res.json()["complaint_draft"]["id"]

    client.post(
        f"/api/v1/complaints/{complaint_id}/approve",
        headers=auth_headers,
        json={"notes": "OK"},
    )
    submit_res = client.post(
        f"/api/v1/complaints/{complaint_id}/submit",
        headers=auth_headers,
    )
    assert submit_res.status_code == 200

    # Simulate official acknowledging and marking in_progress without solving
    with Session(test_engine) as db:
        comp = db.get(Complaint, uuid.UUID(complaint_id))
        assert comp is not None
        assert comp.assigned_official_id is not None
        comp.status = ComplaintStatus.IN_PROGRESS
        db.commit()

    # Citizen lodges 181 reminder on stalled in-progress grievance
    remind_res = client.post(
        f"/api/v1/complaints/{complaint_id}/remind",
        headers=auth_headers,
        json={"reason": "Official marked in progress but no crew arrived."},
    )
    assert remind_res.status_code == 200
    assert remind_res.json()["reminder_count"] == 1
    assert remind_res.json()["escalation_level"] == 1

    with Session(test_engine) as db:
        events = db.scalars(
            select(ComplaintEvent).where(
                ComplaintEvent.complaint_id == uuid.UUID(complaint_id)
            )
        ).all()
        types = {e.event_type for e in events}
        assert "submitted" in types
        assert "escalated" in types
