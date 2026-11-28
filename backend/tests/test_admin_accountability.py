"""Tests for official inaction tracking, repeated-complaint watchlists, notices, and provisioning."""

import uuid
from datetime import UTC, datetime, timedelta

from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.modules.admin.seed_data import seed_official_accounts
from app.modules.auth.models import User
from app.modules.complaints.models import Complaint
from app.modules.jurisdiction.models import Authority, Jurisdiction
from tests.test_admin_priority_and_resolution import (
    _create_submitted_complaint,
    _login_official,
)


def test_accountability_watchlist_flags_official_ignoring_repeated_complaints(
    client: TestClient, auth_headers: dict, test_engine
):
    with Session(test_engine) as db:
        seed_official_accounts(db)
        lighting_off = db.scalar(
            select(User).where(User.email == "je.lighting.mansarovar@jaipurmc.gov.in")
        )
        sanitation_off = db.scalar(
            select(User).where(User.email == "csi.sanitation.civillines@jaipurmc.gov.in")
        )
        assert lighting_off is not None
        assert sanitation_off is not None
        lighting_id = str(lighting_off.id)
        sanitation_id = str(sanitation_off.id)

    admin_headers = _login_official(
        client, "commissioner@jaipurmc.gov.in", "Commissioner@JMC2026"
    )
    lighting_headers = _login_official(
        client, "je.lighting.mansarovar@jaipurmc.gov.in", "Official@JMC2026"
    )
    sanitation_headers = _login_official(
        client, "csi.sanitation.civillines@jaipurmc.gov.in", "Official@JMC2026"
    )

    # Regular official cannot access accountability watchlist
    assert (
        client.get("/api/v1/admin/officials/accountability", headers=lighting_headers).status_code
        == 403
    )

    # Create 2 lighting complaints in Mansarovar Ward 24 + 181 reminders, untouched by official
    l1 = _create_submitted_complaint(
        client, auth_headers, "Streetlight pole 11 off in Mansarovar Ward 24"
    )
    l2 = _create_submitted_complaint(
        client, auth_headers, "Streetlight pole 12 off in Mansarovar Ward 24"
    )
    for cid in (l1, l2):
        assert (
            client.post(
                f"/api/v1/complaints/{cid}/remind",
                headers=auth_headers,
                json={"reason": "No official action after repeated calls"},
            ).status_code
            == 200
        )

    with Session(test_engine) as db:
        now = datetime.now(UTC)
        for cid in (l1, l2):
            c = db.get(Complaint, uuid.UUID(cid))
            assert c is not None
            c.submitted_at = now - timedelta(hours=40)
            c.expected_completion_date = now - timedelta(hours=6)
        db.commit()

    # Create 1 sanitation complaint in Civil Lines Ward 42 and resolve it promptly
    s1 = _create_submitted_complaint(
        client, auth_headers, "Garbage pile-up in Civil Lines Ward 42"
    )
    client.patch(
        f"/api/v1/admin/complaints/{s1}/status",
        headers=sanitation_headers,
        json={"status": "acknowledged", "notes": "Crew assigned immediately."},
    )
    client.patch(
        f"/api/v1/admin/complaints/{s1}/status",
        headers=sanitation_headers,
        json={"status": "resolved", "notes": "Area cleaned and sanitized."},
    )

    res = client.get("/api/v1/admin/officials/accountability", headers=admin_headers)
    assert res.status_code == 200
    data = res.json()

    assert data["summary"]["non_responsive_count"] >= 1
    assert data["summary"]["total_ignored_repeated_complaints"] >= 2

    top_offender = data["officials"][0]
    assert top_offender["official_id"] == lighting_id
    assert top_offender["risk_status"] == "NON_RESPONSIVE"
    assert top_offender["ignored_repeated_complaints_count"] == 2
    assert top_offender["unacknowledged_overdue_count"] == 2
    assert top_offender["total_reminders_received"] == 2
    assert len(top_offender["risk_reasons"]) >= 2

    sanitation_entry = next(
        o for o in data["officials"] if o["official_id"] == sanitation_id
    )
    assert sanitation_entry["risk_status"] == "ON_TRACK"
    assert sanitation_entry["resolved_count"] == 1
    assert sanitation_entry["avg_first_response_hours"] is not None


def test_chronic_area_repeats_without_reminders_still_flag_official(
    client: TestClient, auth_headers: dict, test_engine
):
    with Session(test_engine) as db:
        seed_official_accounts(db)
        civil_off = db.scalar(
            select(User).where(User.email == "je.civil.sanganer@jaipurmc.gov.in")
        )
        assert civil_off is not None
        civil_id = str(civil_off.id)

    admin_headers = _login_official(
        client, "commissioner@jaipurmc.gov.in", "Commissioner@JMC2026"
    )

    # 3 distinct pothole reports in Sanganer Ward 75, zero 181 reminders, all ignored 30h+
    ids = [
        _create_submitted_complaint(
            client,
            auth_headers,
            f"Deep pothole #{idx} on Sanganer main road Ward 75",
        )
        for idx in range(1, 4)
    ]
    with Session(test_engine) as db:
        now = datetime.now(UTC)
        for cid in ids:
            c = db.get(Complaint, uuid.UUID(cid))
            assert c is not None
            c.submitted_at = now - timedelta(hours=30)
        db.commit()

    res = client.get(
        "/api/v1/admin/officials/accountability?only_flagged=true",
        headers=admin_headers,
    )
    assert res.status_code == 200
    flagged = {o["official_id"]: o for o in res.json()["officials"]}
    assert civil_id in flagged
    rec = flagged[civil_id]
    assert rec["risk_status"] == "NON_RESPONSIVE"
    assert rec["chronic_repeat_clusters"] == 1
    assert rec["ignored_repeated_complaints_count"] == 3


def test_official_scorecard_show_cause_notice_and_response_flow(
    client: TestClient, auth_headers: dict, test_engine
):
    with Session(test_engine) as db:
        seed_official_accounts(db)
        lighting_off = db.scalar(
            select(User).where(User.email == "je.lighting.mansarovar@jaipurmc.gov.in")
        )
        assert lighting_off is not None
        lighting_id = str(lighting_off.id)

    admin_headers = _login_official(
        client, "commissioner@jaipurmc.gov.in", "Commissioner@JMC2026"
    )
    lighting_headers = _login_official(
        client, "je.lighting.mansarovar@jaipurmc.gov.in", "Official@JMC2026"
    )
    sanitation_headers = _login_official(
        client, "csi.sanitation.civillines@jaipurmc.gov.in", "Official@JMC2026"
    )

    cid = _create_submitted_complaint(
        client, auth_headers, "Streetlight pole 99 off in Mansarovar Ward 24"
    )
    client.post(
        f"/api/v1/complaints/{cid}/remind",
        headers=auth_headers,
        json={"reason": "Dark road for 3 days"},
    )
    with Session(test_engine) as db:
        c = db.get(Complaint, uuid.UUID(cid))
        assert c is not None
        c.submitted_at = datetime.now(UTC) - timedelta(hours=36)
        db.commit()

    # Scorecard includes stalled repeated complaint
    sc_res = client.get(
        f"/api/v1/admin/officials/{lighting_id}/scorecard", headers=admin_headers
    )
    assert sc_res.status_code == 200
    assert len(sc_res.json()["stalled_and_repeated_complaints"]) == 1

    # Issue show-cause notice linked to stalled complaint
    notice_res = client.post(
        f"/api/v1/admin/officials/{lighting_id}/notices",
        headers=admin_headers,
        json={
            "notice_type": "show_cause",
            "complaint_id": cid,
            "reason": "Zero action taken despite citizen 181 reminder.",
        },
    )
    assert notice_res.status_code == 201
    notice = notice_res.json()
    notice_id = notice["id"]
    assert notice["status"] == "open"
    assert notice["repeated_complaint_count_snapshot"] == 1

    # Notice event is logged on complaint timeline
    comp_detail = client.get(
        f"/api/v1/admin/complaints/{cid}", headers=admin_headers
    ).json()
    assert any(e["event_type"] == "notice_issued" for e in comp_detail["events"])

    # Targeted official sees notice; other official cannot see or respond to it
    assert len(client.get("/api/v1/admin/notices", headers=lighting_headers).json()) == 1
    assert len(client.get("/api/v1/admin/notices", headers=sanitation_headers).json()) == 0
    assert (
        client.post(
            f"/api/v1/admin/notices/{notice_id}/respond",
            headers=sanitation_headers,
            json={"response": "Wrong official attempting response"},
        ).status_code
        == 403
    )

    # Targeted official responds, then Main Authority resolves notice
    resp_res = client.post(
        f"/api/v1/admin/notices/{notice_id}/respond",
        headers=lighting_headers,
        json={"response": "Maintenance van assigned; fixture replacement scheduled today."},
    )
    assert resp_res.status_code == 200
    assert resp_res.json()["status"] == "responded"

    res_notice = client.patch(
        f"/api/v1/admin/notices/{notice_id}/resolve",
        headers=admin_headers,
    )
    assert res_notice.status_code == 200
    assert res_notice.json()["status"] == "resolved"


def test_main_authority_official_provisioning_and_updates(
    client: TestClient, test_engine
):
    with Session(test_engine) as db:
        seed_official_accounts(db)
        admin_user = db.scalar(
            select(User).where(User.email == "commissioner@jaipurmc.gov.in")
        )
        lighting_auth = db.scalar(
            select(Authority).where(Authority.code == "JMC_LIGHTING")
        )
        ward_24 = db.scalar(
            select(Jurisdiction).where(Jurisdiction.code == "IN-RJ-JAI-WARD-24")
        )
        assert admin_user is not None
        assert lighting_auth is not None
        assert ward_24 is not None
        admin_id = str(admin_user.id)
        lighting_id = str(lighting_auth.id)
        ward_24_id = str(ward_24.id)

    admin_headers = _login_official(
        client, "commissioner@jaipurmc.gov.in", "Commissioner@JMC2026"
    )

    # Provision new Ward 24 officer
    create_res = client.post(
        "/api/v1/admin/officials",
        headers=admin_headers,
        json={
            "full_name": "Karan Singh",
            "email": "ward24.lighting@jaipurmc.gov.in",
            "password": "Ward24Password123",
            "role": "official",
            "designation": "Ward 24 Lighting Supervisor",
            "authority_id": lighting_id,
            "jurisdiction_id": ward_24_id,
        },
    )
    assert create_res.status_code == 201
    new_off_id = create_res.json()["id"]
    assert create_res.json()["jurisdiction_name"] == "Ward 24"

    # New official can log in
    new_login = client.post(
        "/api/v1/admin/auth/login",
        json={
            "email": "ward24.lighting@jaipurmc.gov.in",
            "password": "Ward24Password123",
        },
    )
    assert new_login.status_code == 200

    # Deactivate official -> login blocked
    patch_res = client.patch(
        f"/api/v1/admin/officials/{new_off_id}",
        headers=admin_headers,
        json={"is_active": False},
    )
    assert patch_res.status_code == 200
    assert patch_res.json()["is_active"] is False

    blocked_login = client.post(
        "/api/v1/admin/auth/login",
        json={
            "email": "ward24.lighting@jaipurmc.gov.in",
            "password": "Ward24Password123",
        },
    )
    assert blocked_login.status_code == 403

    # Main authority cannot deactivate themselves
    self_deact = client.patch(
        f"/api/v1/admin/officials/{admin_id}",
        headers=admin_headers,
        json={"is_active": False},
    )
    assert self_deact.status_code == 400
