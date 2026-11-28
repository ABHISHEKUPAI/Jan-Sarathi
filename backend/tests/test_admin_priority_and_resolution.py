"""Tests for admin area priority ordering, RBAC scoping, and resolution workflows."""

import uuid
from datetime import UTC, datetime, timedelta

from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.modules.admin.seed_data import seed_official_accounts
from app.modules.auth.models import User
from app.modules.complaints.models import Complaint, ComplaintStatus
from app.modules.jurisdiction.models import Authority, Jurisdiction


def _login_official(client: TestClient, email: str, password: str) -> dict[str, str]:
    res = client.post(
        "/api/v1/admin/auth/login",
        json={"email": email, "password": password},
    )
    assert res.status_code == 200
    return {"Authorization": f"Bearer {res.json()['access_token']}"}


def _create_submitted_complaint(
    client: TestClient,
    citizen_headers: dict[str, str],
    message: str,
) -> str:
    case_res = client.post(
        "/api/v1/cases",
        headers=citizen_headers,
        json={"title": "Civic Issue", "service_type": "grievance"},
    )
    assert case_res.status_code == 201
    case_id = case_res.json()["id"]

    chat_res = client.post(
        f"/api/v1/cases/{case_id}/chat",
        headers=citizen_headers,
        json={"message": message, "language": "en"},
    )
    assert chat_res.status_code == 200
    complaint_id = chat_res.json()["complaint_draft"]["id"]

    app_res = client.post(
        f"/api/v1/complaints/{complaint_id}/approve",
        headers=citizen_headers,
        json={"notes": "Citizen confirmed"},
    )
    assert app_res.status_code == 200

    sub_res = client.post(
        f"/api/v1/complaints/{complaint_id}/submit",
        headers=citizen_headers,
    )
    assert sub_res.status_code == 200
    return complaint_id


def test_draft_and_awaiting_approval_hidden_from_officials(
    client: TestClient, auth_headers: dict, test_engine
):
    with Session(test_engine) as db:
        seed_official_accounts(db)

    admin_headers = _login_official(
        client, "commissioner@jaipurmc.gov.in", "Commissioner@JMC2026"
    )
    official_headers = _login_official(
        client, "je.lighting.mansarovar@jaipurmc.gov.in", "Official@JMC2026"
    )

    case_id = client.post(
        "/api/v1/cases",
        headers=auth_headers,
        json={"title": "Private Draft", "service_type": "grievance"},
    ).json()["id"]

    # Draft complaint
    draft_comp = client.post(
        "/api/v1/complaints",
        headers=auth_headers,
        json={
            "case_id": case_id,
            "category": "street_lighting",
            "description_original": "Unapproved draft light issue in Mansarovar Ward 24",
            "location_address": "Sector 4 Mansarovar",
            "location_ward": "Ward 24",
        },
    ).json()

    # Neither official nor main authority can see draft complaints
    assert client.get("/api/v1/admin/complaints", headers=admin_headers).json()["total"] == 0
    assert client.get("/api/v1/admin/complaints", headers=official_headers).json()["total"] == 0
    assert (
        client.get(
            f"/api/v1/admin/complaints/{draft_comp['id']}", headers=admin_headers
        ).status_code
        == 404
    )


def test_priority_ordering_and_area_grouping(
    client: TestClient, auth_headers: dict, test_engine
):
    with Session(test_engine) as db:
        seed_official_accounts(db)

    admin_headers = _login_official(
        client, "commissioner@jaipurmc.gov.in", "Commissioner@JMC2026"
    )

    # Create 3 submitted complaints
    comp_urgent = _create_submitted_complaint(
        client,
        auth_headers,
        "Streetlight pole JP-10 is sparking live wire near school in Mansarovar Ward 24",
    )
    comp_fresh_mansarovar = _create_submitted_complaint(
        client,
        auth_headers,
        "Streetlight pole JP-11 dark near Sector 2 Mansarovar Ward 24",
    )
    comp_civillines = _create_submitted_complaint(
        client,
        auth_headers,
        "Garbage pile-up in Civil Lines Ward 42",
    )

    # Make comp_urgent severely overdue + reminded + unacknowledged + verified evidence
    with Session(test_engine) as db:
        c = db.get(Complaint, uuid.UUID(comp_urgent))
        assert c is not None
        now = datetime.now(UTC)
        c.submitted_at = now - timedelta(days=7)
        c.expected_completion_date = now - timedelta(days=4)
        c.escalation_level = 1
        c.reminder_count = 2
        c.has_evidence = True
        c.evidence_verified = True
        c.evidence_confidence = 0.9
        db.commit()

    # Queue must return comp_urgent first with CRITICAL priority & factor breakdown
    queue_res = client.get("/api/v1/admin/complaints", headers=admin_headers)
    assert queue_res.status_code == 200
    queue = queue_res.json()
    assert queue["total"] == 3
    ids_in_order = [item["id"] for item in queue["items"]]
    assert ids_in_order[0] == comp_urgent
    # Mansarovar fresh gets area_repeat_cluster boost (2 reports in Ward 24 lighting)
    assert comp_fresh_mansarovar in ids_in_order

    top_item = queue["items"][0]
    assert top_item["priority_band"] == "CRITICAL"
    assert top_item["is_overdue"] is True
    assert top_item["is_unacknowledged_alert"] is True
    assert top_item["is_repeated_unactioned"] is True
    assert top_item["repeat_area_count"] == 2
    factor_keys = {f["key"] for f in top_item["priority_factors"]}
    assert "sla_breached" in factor_keys
    assert "escalation_tier" in factor_keys
    assert "citizen_reminders" in factor_keys
    assert "area_repeat_cluster" in factor_keys
    assert "safety_hazard" in factor_keys

    # Area priority overview (by ward) ranks Ward 24 above Ward 42
    areas_ward = client.get(
        "/api/v1/admin/areas/priority?group_by=ward", headers=admin_headers
    )
    assert areas_ward.status_code == 200
    areas_data = areas_ward.json()
    assert areas_data["overview"]["open_count"] == 3
    assert areas_data["overview"]["breached_count"] == 1
    assert areas_data["areas"][0]["area_name"] == "Ward 24"
    assert areas_data["areas"][0]["open_count"] == 2
    assert areas_data["areas"][1]["area_name"] == "Ward 42"

    # Area priority overview (by zone) ranks Mansarovar Zone above Civil Lines Zone
    areas_zone = client.get(
        "/api/v1/admin/areas/priority?group_by=zone", headers=admin_headers
    )
    assert areas_zone.status_code == 200
    assert areas_zone.json()["areas"][0]["zone_name"] == "Mansarovar Zone"
    assert comp_civillines in ids_in_order


def test_official_scoping_by_zone_and_department(
    client: TestClient, auth_headers: dict, test_engine
):
    with Session(test_engine) as db:
        seed_official_accounts(db)

    lighting_headers = _login_official(
        client, "je.lighting.mansarovar@jaipurmc.gov.in", "Official@JMC2026"
    )

    comp_mansarovar_light = _create_submitted_complaint(
        client,
        auth_headers,
        "Broken streetlight at Sector 3 Mansarovar Ward 24",
    )
    comp_civillines_sanitation = _create_submitted_complaint(
        client,
        auth_headers,
        "Garbage dump outside colony gate Civil Lines Ward 42",
    )

    queue = client.get("/api/v1/admin/complaints", headers=lighting_headers).json()
    assert queue["total"] == 1
    assert queue["items"][0]["id"] == comp_mansarovar_light

    # Direct detail fetch for outside-scope complaint returns 403
    forbidden = client.get(
        f"/api/v1/admin/complaints/{comp_civillines_sanitation}",
        headers=lighting_headers,
    )
    assert forbidden.status_code == 403


def test_official_resolution_workflow_and_citizen_tracking_sync(
    client: TestClient, auth_headers: dict, test_engine
):
    with Session(test_engine) as db:
        seed_official_accounts(db)

    lighting_headers = _login_official(
        client, "je.lighting.mansarovar@jaipurmc.gov.in", "Official@JMC2026"
    )

    complaint_id = _create_submitted_complaint(
        client,
        auth_headers,
        "Streetlight pole 88 off at Sector 5 Mansarovar Ward 24",
    )

    # 1. Acknowledge
    ack_res = client.patch(
        f"/api/v1/admin/complaints/{complaint_id}/status",
        headers=lighting_headers,
        json={"status": "acknowledged", "notes": "Assigned field electrician for inspection."},
    )
    assert ack_res.status_code == 200
    assert ack_res.json()["status"] == "acknowledged"
    assert ack_res.json()["acknowledged_at"] is not None

    # 2. Cannot resolve without meaningful notes
    bad_resolve = client.patch(
        f"/api/v1/admin/complaints/{complaint_id}/status",
        headers=lighting_headers,
        json={"status": "resolved", "notes": "ok"},
    )
    assert bad_resolve.status_code == 400

    # 3. Start work then Resolve
    prog_res = client.patch(
        f"/api/v1/admin/complaints/{complaint_id}/status",
        headers=lighting_headers,
        json={"status": "in_progress", "notes": "Crew dispatched with replacement LED fixture."},
    )
    assert prog_res.status_code == 200

    res_res = client.patch(
        f"/api/v1/admin/complaints/{complaint_id}/status",
        headers=lighting_headers,
        json={"status": "resolved", "notes": "LED fixture replaced and pole tested active."},
    )
    assert res_res.status_code == 200
    res_data = res_res.json()
    assert res_data["status"] == "resolved"
    assert res_data["resolved_at"] is not None
    assert "LED fixture replaced" in res_data["resolution_notes"]

    # 4. Citizen tracking endpoint reflects official resolution & timeline
    track_res = client.get(
        f"/api/v1/complaints/{complaint_id}/track",
        headers=auth_headers,
    )
    assert track_res.status_code == 200
    track_data = track_res.json()
    assert track_data["status"] == "resolved"
    assert track_data["is_overdue"] is False
    event_types = [e["event_type"] for e in track_data["timeline"]]
    assert "submitted" in event_types
    assert "acknowledged" in event_types
    assert "in_progress" in event_types
    assert "resolved" in event_types


def test_main_authority_reassignment_priority_override_and_reopen(
    client: TestClient, auth_headers: dict, test_engine
):
    with Session(test_engine) as db:
        seed_official_accounts(db)
        nodal_vid = db.scalar(
            select(User).where(User.email == "nodal.vidhyadhar@jaipurmc.gov.in")
        )
        civil_auth = db.scalar(
            select(Authority).where(Authority.code == "JMC_CIVIL")
        )
        assert nodal_vid is not None
        assert civil_auth is not None
        nodal_id = str(nodal_vid.id)
        civil_id = str(civil_auth.id)
        mansarovar_zone = db.scalar(
            select(Jurisdiction).where(Jurisdiction.code == "IN-RJ-JAI-ZONE-MANSAROVAR")
        )
        assert mansarovar_zone is not None

    admin_headers = _login_official(
        client, "commissioner@jaipurmc.gov.in", "Commissioner@JMC2026"
    )
    lighting_headers = _login_official(
        client, "je.lighting.mansarovar@jaipurmc.gov.in", "Official@JMC2026"
    )

    comp1 = _create_submitted_complaint(
        client,
        auth_headers,
        "Streetlight flickering at Sector 2 Mansarovar Ward 24",
    )
    comp2 = _create_submitted_complaint(
        client,
        auth_headers,
        "Garbage pile-up in Civil Lines Ward 42",
    )

    # Regular official cannot reassign or override priority
    assert (
        client.post(
            f"/api/v1/admin/complaints/{comp1}/reassign",
            headers=lighting_headers,
            json={"assigned_official_id": nodal_id, "reason": "Unauthorized attempt"},
        ).status_code
        == 403
    )
    assert (
        client.patch(
            f"/api/v1/admin/complaints/{comp1}/priority",
            headers=lighting_headers,
            json={"priority_override": 180, "reason": "Unauthorized attempt"},
        ).status_code
        == 403
    )

    # Main Authority overrides comp1 priority to 190 -> moves strictly to #1
    ov_res = client.patch(
        f"/api/v1/admin/complaints/{comp1}/priority",
        headers=admin_headers,
        json={"priority_override": 190, "reason": "VIP route / hospital junction safety"},
    )
    assert ov_res.status_code == 200
    assert ov_res.json()["priority_score"] == 190
    assert ov_res.json()["is_manual_override"] is True

    queue = client.get("/api/v1/admin/complaints", headers=admin_headers).json()
    assert queue["items"][0]["id"] == comp1

    # Main Authority reassigns comp1 to nodal officer + civil wing
    re_res = client.post(
        f"/api/v1/admin/complaints/{comp1}/reassign",
        headers=admin_headers,
        json={
            "assigned_official_id": nodal_id,
            "authority_id": civil_id,
            "assigned_officer_tier": "Executive Engineer (Special Task Force)",
            "reason": "Escalated due to officer unavailability",
        },
    )
    assert re_res.status_code == 200
    assert re_res.json()["assigned_official_id"] == nodal_id
    assert re_res.json()["authority_id"] == civil_id
    assert any(e["event_type"] == "reassigned" for e in re_res.json()["events"])

    # Resolve then Main Authority closes and reopens -> increments reopened_count
    client.patch(
        f"/api/v1/admin/complaints/{comp2}/status",
        headers=admin_headers,
        json={"status": "resolved", "notes": "Area swept and cleared by team."},
    )
    client.patch(
        f"/api/v1/admin/complaints/{comp2}/status",
        headers=admin_headers,
        json={"status": "closed", "notes": "Verified clean."},
    )
    reopen_res = client.patch(
        f"/api/v1/admin/complaints/{comp2}/status",
        headers=admin_headers,
        json={"status": "in_progress", "notes": "Citizen reported garbage dumped again."},
    )
    assert reopen_res.status_code == 200
    assert reopen_res.json()["reopened_count"] == 1
    assert reopen_res.json()["resolved_at"] is None
    assert reopen_res.json()["status"] == ComplaintStatus.IN_PROGRESS.value
