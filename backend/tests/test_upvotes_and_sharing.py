"""Tests for complaint sharing, community upvoting, and upvote priority scoring."""

import uuid

from sqlalchemy.orm import Session

from app.modules.admin.priority import compute_priority_score
from app.modules.complaints.models import Complaint, ComplaintStatus


def _register_and_login(client, email: str, name: str = "Citizen") -> dict:
    client.post(
        "/api/v1/auth/register",
        json={
            "full_name": name,
            "email": email,
            "password": "SecurePassword123",
        },
    )
    res = client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": "SecurePassword123"},
    )
    assert res.status_code == 200
    return {"Authorization": f"Bearer {res.json()['access_token']}"}


def _create_submitted_complaint(client, auth_headers, test_engine) -> str:
    case_res = client.post(
        "/api/v1/cases",
        json={"title": "Pothole on Tonk Road", "service_type": "road_defects"},
        headers=auth_headers,
    )
    assert case_res.status_code == 201
    case_id = case_res.json()["id"]

    comp_res = client.post(
        "/api/v1/complaints",
        json={
            "case_id": case_id,
            "category": "road_defects",
            "description_original": "Deep pothole near Tonk Road pillar 28",
            "location_address": "Tonk Road Pillar 28",
            "location_ward": "Ward 35",
        },
        headers=auth_headers,
    )
    assert comp_res.status_code == 201
    complaint_id = comp_res.json()["id"]

    # Transition complaint to SUBMITTED in DB
    with Session(test_engine) as db:
        comp = db.get(Complaint, uuid.UUID(complaint_id))
        assert comp is not None
        comp.status = ComplaintStatus.SUBMITTED
        comp.external_grievance_id = "RJ26JMC00000123"
        db.commit()

    return complaint_id


def test_draft_complaint_cannot_be_shared_or_upvoted(client, auth_headers):
    """Unsubmitted drafts must reject sharing and upvoting."""
    case_res = client.post(
        "/api/v1/cases",
        json={"title": "Draft Case", "service_type": "street_lighting"},
        headers=auth_headers,
    )
    case_id = case_res.json()["id"]
    comp_res = client.post(
        "/api/v1/complaints",
        json={
            "case_id": case_id,
            "category": "street_lighting",
            "description_original": "Broken streetlight",
        },
        headers=auth_headers,
    )
    complaint_id = comp_res.json()["id"]

    share_res = client.post(f"/api/v1/complaints/{complaint_id}/share", headers=auth_headers)
    assert share_res.status_code == 400

    other_headers = _register_and_login(client, "other_draft@example.com", "Other User")
    upvote_res = client.post(f"/api/v1/complaints/{complaint_id}/upvote", headers=other_headers)
    assert upvote_res.status_code == 404


def test_share_and_multi_user_upvote_lifecycle(client, auth_headers, test_engine):
    """Owner can share a submitted complaint; other users can upvote/toggle; self-upvote blocked."""
    complaint_id = _create_submitted_complaint(client, auth_headers, test_engine)

    # 1. Owner generates share link
    share_res = client.post(f"/api/v1/complaints/{complaint_id}/share", headers=auth_headers)
    assert share_res.status_code == 200
    share_token = share_res.json()["share_token"]
    assert share_token

    # 2. Unauthenticated visitor can view shared issue
    public_res = client.get(f"/api/v1/complaints/shared/{share_token}")
    assert public_res.status_code == 200
    public_data = public_res.json()
    assert public_data["id"] == complaint_id
    assert public_data["upvote_count"] == 0
    assert public_data["has_upvoted"] is False
    assert public_data["is_owner"] is False

    # 3. Owner cannot upvote their own complaint
    self_upvote = client.post(f"/api/v1/complaints/{complaint_id}/upvote", headers=auth_headers)
    assert self_upvote.status_code == 400

    # 4. Second user upvotes
    user2_headers = _register_and_login(client, "citizen2@example.com", "Citizen Two")
    up2 = client.post(f"/api/v1/complaints/{complaint_id}/upvote", headers=user2_headers)
    assert up2.status_code == 200
    assert up2.json()["upvote_count"] == 1
    assert up2.json()["has_upvoted"] is True

    # 5. Third user upvotes -> count becomes 2
    user3_headers = _register_and_login(client, "citizen3@example.com", "Citizen Three")
    up3 = client.post(f"/api/v1/complaints/{complaint_id}/upvote", headers=user3_headers)
    assert up3.status_code == 200
    assert up3.json()["upvote_count"] == 2
    assert up3.json()["has_upvoted"] is True

    # 6. Shared endpoint reflects has_upvoted=True for user2
    shared_u2 = client.get(f"/api/v1/complaints/shared/{share_token}", headers=user2_headers)
    assert shared_u2.status_code == 200
    assert shared_u2.json()["upvote_count"] == 2
    assert shared_u2.json()["has_upvoted"] is True

    # 7. Second user toggles upvote off -> count becomes 1
    down2 = client.post(f"/api/v1/complaints/{complaint_id}/upvote", headers=user2_headers)
    assert down2.status_code == 200
    assert down2.json()["upvote_count"] == 1
    assert down2.json()["has_upvoted"] is False


def test_upvotes_and_image_evidence_increase_priority_score(test_engine):
    """Priority score increases with both community upvotes and verified image evidence."""
    base = Complaint(
        case_id=uuid.uuid4(),
        user_id=uuid.uuid4(),
        category="road_defects",
        description_original="Pothole on main road",
        status=ComplaintStatus.SUBMITTED,
        has_evidence=False,
        evidence_verified=False,
        upvote_count=0,
        reminder_count=0,
        escalation_level=0,
        reopened_count=0,
    )
    base_score = compute_priority_score(base)

    with_evidence_and_upvotes = Complaint(
        case_id=uuid.uuid4(),
        user_id=uuid.uuid4(),
        category="road_defects",
        description_original="Pothole on main road",
        status=ComplaintStatus.SUBMITTED,
        has_evidence=True,
        evidence_verified=True,
        evidence_confidence=0.9,
        upvote_count=4,
        reminder_count=0,
        escalation_level=0,
        reopened_count=0,
    )
    boosted_score = compute_priority_score(with_evidence_and_upvotes)

    assert boosted_score.effective_score > base_score.effective_score
    factor_keys = {f.key for f in boosted_score.factors}
    assert "cv_evidence" in factor_keys
    assert "community_upvotes" in factor_keys
