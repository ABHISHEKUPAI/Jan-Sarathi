"""Integration tests for complaint dispatch, live tracking, and 181 reminders."""

from fastapi.testclient import TestClient


def create_approved_complaint(client: TestClient, auth_headers: dict) -> dict:
    """Helper to create a case, chat to complete draft, and approve it."""
    # 1. Create case
    case_res = client.post(
        "/api/v1/cases",
        headers=auth_headers,
        json={
            "title": "Streetlight Repair Case",
            "service_type": "Municipal Grievance",
        },
    )
    assert case_res.status_code == 201
    case_id = case_res.json()["id"]

    # 2. Chat to prepare complete draft
    chat_res = client.post(
        f"/api/v1/cases/{case_id}/chat",
        headers=auth_headers,
        json={
            "message": "Streetlight pole JP-404 broken at Sector 4 Mansarovar Ward 24.",
            "language": "en",
        },
    )
    assert chat_res.status_code == 200
    complaint_id = chat_res.json()["complaint_draft"]["id"]

    # 3. Approve complaint
    approve_res = client.post(
        f"/api/v1/complaints/{complaint_id}/approve",
        headers=auth_headers,
        json={"notes": "Approved for submission"},
    )
    assert approve_res.status_code == 200

    return {
        "case_id": case_id,
        "complaint_id": complaint_id,
    }


def test_submit_approved_complaint_success(
    client: TestClient, auth_headers: dict
):
    ctx = create_approved_complaint(client, auth_headers)
    complaint_id = ctx["complaint_id"]

    response = client.post(
        f"/api/v1/complaints/{complaint_id}/submit",
        headers=auth_headers,
    )
    assert response.status_code == 200

    data = response.json()
    assert data["complaint_id"] == complaint_id
    assert len(data["external_grievance_id"]) == 15
    assert data["external_grievance_id"].startswith("RJ26")
    assert "Junior Engineer (Electrical)" in data["assigned_officer_tier"]
    assert data["expected_resolution_days"] == 3
    assert "Jaipur Samadhan" in data["channel_name"]

    # Verify status in database
    comp_res = client.get(
        f"/api/v1/complaints/{complaint_id}",
        headers=auth_headers,
    )
    assert comp_res.status_code == 200
    comp = comp_res.json()
    assert comp["status"] == "submitted"
    assert comp["external_grievance_id"] == data["external_grievance_id"]
    assert comp["submitted_at"] is not None


def test_submit_draft_complaint_fails(client: TestClient, auth_headers: dict):
    # Create case
    case_res = client.post(
        "/api/v1/cases",
        headers=auth_headers,
        json={"title": "Test Case", "service_type": "Municipal"},
    )
    case_id = case_res.json()["id"]

    # Create raw complaint in draft
    create_res = client.post(
        "/api/v1/complaints",
        headers=auth_headers,
        json={
            "case_id": case_id,
            "category": "street_lighting",
            "description_original": "Light off",
        },
    )
    complaint_id = create_res.json()["id"]

    # Attempt to submit without approval
    submit_res = client.post(
        f"/api/v1/complaints/{complaint_id}/submit",
        headers=auth_headers,
    )
    assert submit_res.status_code == 400
    assert "Only approved complaints" in submit_res.json()["detail"]


def test_double_submission_fails(client: TestClient, auth_headers: dict):
    ctx = create_approved_complaint(client, auth_headers)
    complaint_id = ctx["complaint_id"]

    # Submit first time -> 200
    res1 = client.post(
        f"/api/v1/complaints/{complaint_id}/submit",
        headers=auth_headers,
    )
    assert res1.status_code == 200

    # Submit second time -> 400
    res2 = client.post(
        f"/api/v1/complaints/{complaint_id}/submit",
        headers=auth_headers,
    )
    assert res2.status_code == 400
    assert "already been submitted" in res2.json()["detail"]


def test_track_complaint_lifecycle(client: TestClient, auth_headers: dict):
    ctx = create_approved_complaint(client, auth_headers)
    complaint_id = ctx["complaint_id"]

    # Submit to gateway
    client.post(
        f"/api/v1/complaints/{complaint_id}/submit",
        headers=auth_headers,
    )

    # Track complaint
    track_res = client.get(
        f"/api/v1/complaints/{complaint_id}/track",
        headers=auth_headers,
    )
    assert track_res.status_code == 200

    data = track_res.json()
    assert data["status"] == "submitted"
    assert data["external_grievance_id"] is not None
    assert data["expected_resolution_days"] == 3
    assert data["is_overdue"] is False
    assert data["reminder_count"] == 0
    assert data["escalation_level"] == 0
    assert "Junior Engineer" in data["assigned_officer_tier"]

    # Verify timeline events
    event_types = [e["event_type"] for e in data["timeline"]]
    assert "draft_created" in event_types
    assert "approved" in event_types
    assert "submitted" in event_types


def test_181_reminder_escalation_lifecycle(
    client: TestClient, auth_headers: dict
):
    ctx = create_approved_complaint(client, auth_headers)
    complaint_id = ctx["complaint_id"]

    # Submit complaint
    client.post(
        f"/api/v1/complaints/{complaint_id}/submit",
        headers=auth_headers,
    )

    # 1. Lodge First Reminder -> Escalate to Executive Engineer
    remind_1 = client.post(
        f"/api/v1/complaints/{complaint_id}/remind",
        headers=auth_headers,
        json={"reason": "No response for 3 days"},
    )
    assert remind_1.status_code == 200
    data_1 = remind_1.json()
    assert data_1["reminder_count"] == 1
    assert data_1["escalation_level"] == 1
    assert "Junior Engineer" in data_1["previous_officer_tier"]
    assert "Executive Engineer" in data_1["new_officer_tier"]
    assert "First Appellate Authority" in data_1["new_officer_tier"]

    # 2. Lodge Second Reminder -> Escalate to Monitoring Cell
    remind_2 = client.post(
        f"/api/v1/complaints/{complaint_id}/remind",
        headers=auth_headers,
        json={"reason": "Critical safety hazard persists"},
    )
    assert remind_2.status_code == 200
    data_2 = remind_2.json()
    assert data_2["reminder_count"] == 2
    assert data_2["escalation_level"] == 2
    assert "Special Monitoring Cell" in data_2["new_officer_tier"]

    # 3. Track again and verify escalated timeline
    track_res = client.get(
        f"/api/v1/complaints/{complaint_id}/track",
        headers=auth_headers,
    )
    assert track_res.status_code == 200
    track_data = track_res.json()
    assert track_data["reminder_count"] == 2
    assert track_data["escalation_level"] == 2
    assert any(e["event_type"] == "escalated" for e in track_data["timeline"])


def test_remind_unsubmitted_complaint_fails(
    client: TestClient, auth_headers: dict
):
    ctx = create_approved_complaint(client, auth_headers)
    complaint_id = ctx["complaint_id"]

    # Approved but not submitted -> remind should fail
    response = client.post(
        f"/api/v1/complaints/{complaint_id}/remind",
        headers=auth_headers,
    )
    assert response.status_code == 400
    assert "Only officially submitted" in response.json()["detail"]


def test_multi_tenant_isolation_on_dispatch_and_tracking(
    client: TestClient, auth_headers: dict
):
    # User A creates & approves complaint
    ctx = create_approved_complaint(client, auth_headers)
    complaint_id = ctx["complaint_id"]

    # Register User B
    client.post(
        "/api/v1/auth/register",
        json={
            "full_name": "User B",
            "email": "userb@example.com",
            "password": "password123",
        },
    )
    login_b = client.post(
        "/api/v1/auth/login",
        json={"email": "userb@example.com", "password": "password123"},
    )
    token_b = login_b.json()["access_token"]
    headers_b = {"Authorization": f"Bearer {token_b}"}

    # User B cannot submit User A's complaint
    submit_b = client.post(
        f"/api/v1/complaints/{complaint_id}/submit",
        headers=headers_b,
    )
    assert submit_b.status_code == 404

    # User B cannot track User A's complaint
    track_b = client.get(
        f"/api/v1/complaints/{complaint_id}/track",
        headers=headers_b,
    )
    assert track_b.status_code == 404

    # User B cannot remind User A's complaint
    remind_b = client.post(
        f"/api/v1/complaints/{complaint_id}/remind",
        headers=headers_b,
    )
    assert remind_b.status_code == 404


def test_assistant_chat_on_submitted_complaint(
    client: TestClient, auth_headers: dict
):
    ctx = create_approved_complaint(client, auth_headers)
    case_id = ctx["case_id"]
    complaint_id = ctx["complaint_id"]

    # Submit complaint
    sub_res = client.post(
        f"/api/v1/complaints/{complaint_id}/submit",
        headers=auth_headers,
    )
    grievance_id = sub_res.json()["external_grievance_id"]

    # Citizen chats in case
    chat_res = client.post(
        f"/api/v1/cases/{case_id}/chat",
        headers=auth_headers,
        json={"message": "Can I edit this complaint?", "language": "en"},
    )
    assert chat_res.status_code == 200
    data = chat_res.json()
    assert data["intent"] == "already_approved"
    assert grievance_id in data["reply"]
    assert "Junior Engineer" in data["reply"]


def test_citizen_confirm_resolved_updates_status_and_timeline(
    client: TestClient, auth_headers: dict
):
    """Citizen can confirm a submitted issue is sorted, marking it resolved."""
    ctx = create_approved_complaint(client, auth_headers)
    complaint_id = ctx["complaint_id"]

    sub_res = client.post(
        f"/api/v1/complaints/{complaint_id}/submit",
        headers=auth_headers,
    )
    assert sub_res.status_code == 200

    confirm_res = client.post(
        f"/api/v1/complaints/{complaint_id}/confirm-resolved",
        json={"note": "Streetlight repaired and working"},
        headers=auth_headers,
    )
    assert confirm_res.status_code == 200
    body = confirm_res.json()
    assert body["status"] == "resolved"
    assert any(
        ev["event_type"] == "citizen_confirmed_resolved" for ev in body["timeline"]
    )
