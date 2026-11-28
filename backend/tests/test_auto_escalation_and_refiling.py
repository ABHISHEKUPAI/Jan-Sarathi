"""Integration and unit tests for automated SLA escalation, 181 auto-refiling, and notifications."""

import uuid
from datetime import UTC, datetime, timedelta

from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session, sessionmaker

from app.core.scheduler import EscalationScheduler
from app.modules.admin.seed_data import seed_official_accounts
from app.modules.complaints.models import (
    Complaint,
    NoticeStatus,
    NoticeType,
    OfficialAccountabilityNotice,
)
from app.modules.dispatch.escalation import run_auto_escalation_sweep
from tests.test_admin_priority_and_resolution import (
    _create_submitted_complaint,
    _login_official,
)


def test_auto_escalation_tier1_and_tier2_progression_with_refiling_and_notifications(
    client: TestClient, auth_headers: dict, test_engine
):
    with Session(test_engine) as db:
        seed_official_accounts(db)

    admin_headers = _login_official(
        client, "commissioner@jaipurmc.gov.in", "Commissioner@JMC2026"
    )
    lighting_headers = _login_official(
        client, "je.lighting.mansarovar@jaipurmc.gov.in", "Official@JMC2026"
    )

    cid = _create_submitted_complaint(
        client, auth_headers, "Streetlight pole 88 dark in Mansarovar Ward 24"
    )

    # Regular official cannot manually trigger global escalation sweep
    assert (
        client.post("/api/v1/admin/escalation/run", headers=lighting_headers).status_code
        == 403
    )

    # Initially not eligible (just submitted)
    track_init = client.get(f"/api/v1/complaints/{cid}/track", headers=auth_headers)
    assert track_init.status_code == 200
    t_data = track_init.json()
    assert t_data["auto_escalated"] is False
    assert t_data["auto_refiled_count"] == 0
    assert t_data["auto_escalation_eligible_now"] is False
    assert t_data["next_auto_escalation_at"] is not None

    dry_init = client.post(
        "/api/v1/admin/escalation/run?dry_run=true", headers=admin_headers
    )
    assert dry_init.status_code == 200
    assert dry_init.json()["escalated_count"] == 0
    assert dry_init.json()["eligible_count"] == 0

    # Simulate 26 hours passing with zero official acknowledgement
    now = datetime.now(UTC)
    with Session(test_engine) as db:
        comp = db.get(Complaint, uuid.UUID(cid))
        assert comp is not None
        comp.submitted_at = now - timedelta(hours=26)
        comp.next_auto_escalation_at = now - timedelta(hours=2)
        db.commit()

    # Dry run previews Tier 1 escalation without mutating
    dry_res = client.post(
        "/api/v1/admin/escalation/run?dry_run=true", headers=admin_headers
    )
    assert dry_res.status_code == 200
    assert dry_res.json()["eligible_count"] == 1
    assert dry_res.json()["escalated_count"] == 0
    assert dry_res.json()["actions"][0]["new_level"] == 1

    # Execute sweep -> Tier 0 -> Tier 1 + auto-refile + notification + case chat update
    run1 = client.post("/api/v1/admin/escalation/run", headers=admin_headers)
    assert run1.status_code == 200
    r1_data = run1.json()
    assert r1_data["escalated_count"] == 1
    action1 = r1_data["actions"][0]
    assert action1["previous_level"] == 0
    assert action1["new_level"] == 1
    assert "First Appellate Authority" in action1["new_officer_tier"]
    assert action1["refiled_grievance_id"].startswith("RJ26SAM")
    assert len(action1["refiled_grievance_id"]) == 15

    # Idempotency check: immediate second sweep must NOT double-escalate due to 24h cooldown
    run_repeat = client.post("/api/v1/admin/escalation/run", headers=admin_headers)
    assert run_repeat.status_code == 200
    assert run_repeat.json()["escalated_count"] == 0

    # Verify citizen tracking reflects auto-refiling & timeline milestone
    track_t1 = client.get(f"/api/v1/complaints/{cid}/track", headers=auth_headers)
    assert track_t1.status_code == 200
    t1 = track_t1.json()
    assert t1["auto_escalated"] is True
    assert t1["auto_refiled_count"] == 1
    assert t1["escalation_level"] == 1
    assert t1["reminder_count"] == 1
    assert t1["refiled_grievance_id"] == action1["refiled_grievance_id"]
    assert any(ev["event_type"] == "auto_escalated" for ev in t1["timeline"])

    # Verify citizen notification created and readable
    notif_res = client.get("/api/v1/notifications", headers=auth_headers)
    assert notif_res.status_code == 200
    notifs = notif_res.json()
    assert notifs["unread_count"] == 1
    assert notifs["items"][0]["refiled_grievance_id"] == action1["refiled_grievance_id"]
    notif_id = notifs["items"][0]["id"]

    # Verify proactive message posted to citizen case chat
    case_id = t1["case_id"]
    msgs_res = client.get(f"/api/v1/cases/{case_id}/messages", headers=auth_headers)
    assert msgs_res.status_code == 200
    assert any("Automated SLA Watchdog Update" in m["content"] for m in msgs_res.json())

    # Mark single notification read
    read_res = client.post(
        f"/api/v1/notifications/{notif_id}/read", headers=auth_headers
    )
    assert read_res.status_code == 200
    assert read_res.json()["is_read"] is True

    # Simulate Tier 1 cooldown elapsed + SLA deadline expired -> sweep escalates to Tier 2 & issues directive notice
    with Session(test_engine) as db:
        comp = db.get(Complaint, uuid.UUID(cid))
        assert comp is not None
        comp.last_auto_escalation_at = now - timedelta(hours=26)
        comp.next_auto_escalation_at = now - timedelta(hours=2)
        comp.expected_completion_date = now - timedelta(hours=1)
        db.commit()

    run2 = client.post("/api/v1/admin/escalation/run", headers=admin_headers)
    assert run2.status_code == 200
    r2_data = run2.json()
    assert r2_data["escalated_count"] == 1
    assert r2_data["accountability_notices_issued"] == 1
    action2 = r2_data["actions"][0]
    assert action2["previous_level"] == 1
    assert action2["new_level"] == 2
    assert action2["accountability_notice_issued"] is True
    assert action2["refiled_grievance_id"] != action1["refiled_grievance_id"]

    # Verify automatic ESCALATION_DIRECTIVE notice was persisted for assigned official
    with Session(test_engine) as db:
        notices = list(
            db.scalars(
                select(OfficialAccountabilityNotice).where(
                    OfficialAccountabilityNotice.complaint_id == uuid.UUID(cid)
                )
            ).all()
        )
        assert len(notices) == 1
        assert notices[0].notice_type == NoticeType.ESCALATION_DIRECTIVE
        assert notices[0].status == NoticeStatus.OPEN

    # Mark all notifications read
    read_all = client.post("/api/v1/notifications/read-all", headers=auth_headers)
    assert read_all.status_code == 200
    assert read_all.json()["marked_read"] == 1

    notif_after = client.get("/api/v1/notifications?unread_only=true", headers=auth_headers)
    assert notif_after.status_code == 200
    assert notif_after.json()["unread_count"] == 0
    assert notif_after.json()["items"] == []


def test_acknowledged_complaint_only_escalates_on_sla_breach_and_resolved_never_escalates(
    client: TestClient, auth_headers: dict, test_engine
):
    with Session(test_engine) as db:
        seed_official_accounts(db)

    admin_headers = _login_official(
        client, "commissioner@jaipurmc.gov.in", "Commissioner@JMC2026"
    )
    sanitation_headers = _login_official(
        client, "csi.sanitation.civillines@jaipurmc.gov.in", "Official@JMC2026"
    )

    c_ack = _create_submitted_complaint(
        client, auth_headers, "Garbage overflowing near Civil Lines Ward 42"
    )
    c_res = _create_submitted_complaint(
        client, auth_headers, "Garbage on corner in Civil Lines Ward 42"
    )

    # Acknowledge c_ack promptly
    assert (
        client.patch(
            f"/api/v1/admin/complaints/{c_ack}/status",
            headers=sanitation_headers,
            json={"status": "acknowledged", "notes": "Assigned sanitation vehicle."},
        ).status_code
        == 200
    )

    # Acknowledge and resolve c_res promptly
    client.patch(
        f"/api/v1/admin/complaints/{c_res}/status",
        headers=sanitation_headers,
        json={"status": "acknowledged", "notes": "Crew dispatched."},
    )
    client.patch(
        f"/api/v1/admin/complaints/{c_res}/status",
        headers=sanitation_headers,
        json={"status": "resolved", "notes": "Garbage cleared cleanly."},
    )

    # Age both past 30h, with c_ack STILL before expected_completion_date and c_res past SLA
    now = datetime.now(UTC)
    with Session(test_engine) as db:
        comp_ack = db.get(Complaint, uuid.UUID(c_ack))
        comp_res = db.get(Complaint, uuid.UUID(c_res))
        assert comp_ack is not None and comp_res is not None
        comp_ack.submitted_at = now - timedelta(hours=30)
        comp_ack.expected_completion_date = now + timedelta(hours=12)
        comp_res.submitted_at = now - timedelta(hours=80)
        comp_res.expected_completion_date = now - timedelta(hours=10)
        db.commit()

    # Neither should escalate yet (c_ack is acknowledged & within SLA; c_res is resolved)
    sweep1 = client.post("/api/v1/admin/escalation/run", headers=admin_headers)
    assert sweep1.status_code == 200
    assert sweep1.json()["escalated_count"] == 0

    # Now breach c_ack's SLA deadline -> c_ack auto-escalates, c_res still skipped
    with Session(test_engine) as db:
        comp_ack = db.get(Complaint, uuid.UUID(c_ack))
        assert comp_ack is not None
        comp_ack.expected_completion_date = now - timedelta(hours=2)
        db.commit()

    sweep2 = client.post("/api/v1/admin/escalation/run", headers=admin_headers)
    assert sweep2.status_code == 200
    s2 = sweep2.json()
    assert s2["escalated_count"] == 1
    assert s2["actions"][0]["complaint_id"] == c_ack
    assert s2["actions"][0]["trigger_code"] == "sla_breached"


def test_escalation_scheduler_run_once_updates_snapshot(
    client: TestClient, auth_headers: dict, test_engine
):
    cid = _create_submitted_complaint(
        client, auth_headers, "Broken street light in Mansarovar Ward 24"
    )
    future_now = datetime.now(UTC) + timedelta(hours=28)

    TestSessionLocal = sessionmaker(bind=test_engine, autoflush=False, expire_on_commit=False)
    scheduler = EscalationScheduler(
        session_factory=TestSessionLocal,
        interval_seconds=60,
        initial_delay_seconds=0,
    )
    result = scheduler.run_once(now=future_now)
    assert result.escalated_count == 1
    assert result.actions[0].complaint_id == uuid.UUID(cid)

    snap = scheduler.status_snapshot()
    assert snap["total_runs"] == 1
    assert snap["total_escalations"] == 1
    assert snap["last_run_at"] is not None
    assert snap["last_error"] is None

    # Direct sweep on second call with same timestamp is idempotent
    with TestSessionLocal() as db:
        res2 = run_auto_escalation_sweep(db=db, now=future_now)
        assert res2.escalated_count == 0
