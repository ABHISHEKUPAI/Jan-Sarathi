import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.modules.auth.models import User
from app.modules.cases.models import Case


def test_create_case(client, auth_headers, test_engine):
    response = client.post(
        "/api/v1/cases",
        json={
            "title": "Apply for building permission",
            "service_type": "building_permission",
            "description": "Residential construction",
        },
        headers=auth_headers,
    )

    assert response.status_code == 201

    data = response.json()

    assert data["title"] == "Apply for building permission"
    assert data["service_type"] == "building_permission"
    assert data["description"] == "Residential construction"
    assert data["status"] == "draft"
    assert "id" in data
    assert "user_id" in data
    assert "created_at" in data
    assert "updated_at" in data

    # Verify that the case belongs to the authenticated user in the database.
    with Session(test_engine) as db:
        user = db.scalar(
            select(User).where(User.email == "caseuser@example.com")
        )
        assert user is not None
        assert data["user_id"] == str(user.id)

        case = db.scalar(
            select(Case).where(Case.id == data["id"])
        )
        assert case is not None
        assert case.user_id == user.id


def test_get_case(client, auth_headers):
    create_response = client.post(
        "/api/v1/cases",
        json={
            "title": "Apply for water connection",
            "service_type": "water_connection",
        },
        headers=auth_headers,
    )

    assert create_response.status_code == 201
    created_case = create_response.json()
    case_id = created_case["id"]

    response = client.get(
        f"/api/v1/cases/{case_id}",
        headers=auth_headers,
    )

    assert response.status_code == 200
    data = response.json()
    assert data["id"] == case_id
    assert data["title"] == "Apply for water connection"
    assert data["user_id"] == created_case["user_id"]


def test_get_nonexistent_case(client, auth_headers):
    response = client.get(
        "/api/v1/cases/00000000-0000-0000-0000-000000000000",
        headers=auth_headers,
    )

    assert response.status_code == 404
    assert response.json()["detail"] == "Case not found"


def test_get_cases(client, auth_headers):
    client.post(
        "/api/v1/cases",
        json={
            "title": "Building permission",
            "service_type": "building_permission",
        },
        headers=auth_headers,
    )

    client.post(
        "/api/v1/cases",
        json={
            "title": "Water connection",
            "service_type": "water_connection",
        },
        headers=auth_headers,
    )

    response = client.get(
        "/api/v1/cases",
        headers=auth_headers,
    )

    assert response.status_code == 200

    data = response.json()

    assert len(data) == 2
    assert {case["title"] for case in data} == {
        "Building permission",
        "Water connection",
    }


def test_update_case(client, auth_headers):
    create_response = client.post(
        "/api/v1/cases",
        json={
            "title": "Building Permission",
            "service_type": "building_permission",
            "description": "Initial description",
        },
        headers=auth_headers,
    )

    assert create_response.status_code == 201

    case_id = create_response.json()["id"]

    response = client.patch(
        f"/api/v1/cases/{case_id}",
        json={
            "title": "Updated Building Permission",
            "status": "in_progress",
        },
        headers=auth_headers,
    )

    assert response.status_code == 200

    data = response.json()

    assert data["title"] == "Updated Building Permission"
    assert data["status"] == "in_progress"
    assert data["description"] == "Initial description"


def test_update_case_with_invalid_title(client, auth_headers):
    create_response = client.post(
        "/api/v1/cases",
        json={
            "title": "Building Permission",
            "service_type": "building_permission",
        },
        headers=auth_headers,
    )

    assert create_response.status_code == 201

    case_id = create_response.json()["id"]

    response = client.patch(
        f"/api/v1/cases/{case_id}",
        json={"title": ""},
        headers=auth_headers,
    )

    assert response.status_code == 422


def test_update_nonexistent_case(client, auth_headers):
    response = client.patch(
        "/api/v1/cases/00000000-0000-0000-0000-000000000000",
        json={"title": "Updated title"},
        headers=auth_headers,
    )

    assert response.status_code == 404
    assert response.json()["detail"] == "Case not found"


def test_unauthenticated_case_requests(client):
    # Unauthenticated create
    create_res = client.post(
        "/api/v1/cases",
        json={
            "title": "Apply for building permission",
            "service_type": "building_permission",
        },
    )
    assert create_res.status_code == 401

    # Unauthenticated list
    list_res = client.get("/api/v1/cases")
    assert list_res.status_code == 401

    fake_id = "00000000-0000-0000-0000-000000000000"

    # Unauthenticated get
    get_res = client.get(f"/api/v1/cases/{fake_id}")
    assert get_res.status_code == 401

    # Unauthenticated update
    patch_res = client.patch(
        f"/api/v1/cases/{fake_id}",
        json={"title": "Unauthorized"},
    )
    assert patch_res.status_code == 401


def test_cannot_transfer_ownership_via_patch(client, auth_headers):
    # Refinement B: CaseUpdate must forbid user_id field
    create_response = client.post(
        "/api/v1/cases",
        json={
            "title": "My Private Case",
            "service_type": "grievance",
        },
        headers=auth_headers,
    )
    assert create_response.status_code == 201
    case_id = create_response.json()["id"]

    other_user_id = str(uuid.uuid4())
    patch_response = client.patch(
        f"/api/v1/cases/{case_id}",
        json={
            "title": "Attempted Transfer",
            "user_id": other_user_id,
        },
        headers=auth_headers,
    )
    # Extra fields must be forbidden by CaseUpdate
    assert patch_response.status_code == 422


def test_case_isolation_between_users(client):
    # Refinement D: Two users cannot see or modify each other's cases
    # 1. Register User A
    client.post(
        "/api/v1/auth/register",
        json={
            "full_name": "User Alpha",
            "email": "usera@example.com",
            "password": "Password123Alpha",
        },
    )
    token_a = client.post(
        "/api/v1/auth/login",
        json={
            "email": "usera@example.com",
            "password": "Password123Alpha",
        },
    ).json()["access_token"]
    headers_a = {"Authorization": f"Bearer {token_a}"}

    # 2. Register User B
    client.post(
        "/api/v1/auth/register",
        json={
            "full_name": "User Beta",
            "email": "userb@example.com",
            "password": "Password123Beta",
        },
    )
    token_b = client.post(
        "/api/v1/auth/login",
        json={
            "email": "userb@example.com",
            "password": "Password123Beta",
        },
    ).json()["access_token"]
    headers_b = {"Authorization": f"Bearer {token_b}"}

    # 3. User A creates 2 cases
    res_a1 = client.post(
        "/api/v1/cases",
        json={"title": "Alpha Case 1", "service_type": "sanitation"},
        headers=headers_a,
    )
    assert res_a1.status_code == 201
    case_a1_id = res_a1.json()["id"]

    res_a2 = client.post(
        "/api/v1/cases",
        json={"title": "Alpha Case 2", "service_type": "roads"},
        headers=headers_a,
    )
    assert res_a2.status_code == 201

    # 4. User B creates 1 case
    res_b1 = client.post(
        "/api/v1/cases",
        json={"title": "Beta Case 1", "service_type": "electricity"},
        headers=headers_b,
    )
    assert res_b1.status_code == 201
    case_b1_id = res_b1.json()["id"]

    # 5. User A GET /cases -> only User A's 2 cases
    cases_a = client.get("/api/v1/cases", headers=headers_a).json()
    assert len(cases_a) == 2
    assert {c["title"] for c in cases_a} == {"Alpha Case 1", "Alpha Case 2"}

    # 6. User B GET /cases -> only User B's 1 case
    cases_b = client.get("/api/v1/cases", headers=headers_b).json()
    assert len(cases_b) == 1
    assert cases_b[0]["title"] == "Beta Case 1"

    # 7. Cross-user access denial: User B accessing User A's case returns 404
    get_cross = client.get(f"/api/v1/cases/{case_a1_id}", headers=headers_b)
    assert get_cross.status_code == 404
    assert get_cross.json()["detail"] == "Case not found"

    # 8. Cross-user update denial: User B updating User A's case returns 404
    patch_cross = client.patch(
        f"/api/v1/cases/{case_a1_id}",
        json={"title": "Hacked Title"},
        headers=headers_b,
    )
    assert patch_cross.status_code == 404
    assert patch_cross.json()["detail"] == "Case not found"

    # 9. User A accessing User B's case returns 404
    get_cross_a = client.get(f"/api/v1/cases/{case_b1_id}", headers=headers_a)
    assert get_cross_a.status_code == 404


def test_unowned_case_returns_404(client, auth_headers, test_engine):
    # Refinement A: A legacy case with user_id = NULL cannot be accessed or listed
    with Session(test_engine) as db:
        legacy_case = Case(
            title="Legacy Unowned Case",
            service_type="legacy",
            user_id=None,
        )
        db.add(legacy_case)
        db.commit()
        db.refresh(legacy_case)
        legacy_id = legacy_case.id

    # Should not appear in authenticated user's list
    list_res = client.get("/api/v1/cases", headers=auth_headers)
    assert list_res.status_code == 200
    assert not any(c["id"] == str(legacy_id) for c in list_res.json())

    # Direct access returns 404
    get_res = client.get(f"/api/v1/cases/{legacy_id}", headers=auth_headers)
    assert get_res.status_code == 404

    # Update returns 404
    patch_res = client.patch(
        f"/api/v1/cases/{legacy_id}",
        json={"title": "Attempt Claim"},
        headers=auth_headers,
    )
    assert patch_res.status_code == 404


# ---------------------------------------------------------------------------
# Human-In-The-Loop Approval Gateway Tests
# ---------------------------------------------------------------------------


def test_case_approve_no_draft(client, auth_headers):
    """POST /api/v1/cases/{case_id}/approve should return 400 when no complaint draft exists."""
    case_res = client.post(
        "/api/v1/cases",
        json={"title": "Empty Case", "service_type": "grievance"},
        headers=auth_headers,
    )
    assert case_res.status_code == 201
    case_id = case_res.json()["id"]

    fake_hash = "a" * 64
    approve_res = client.post(
        f"/api/v1/cases/{case_id}/approve",
        json={"payload_checksum_sha256": fake_hash},
        headers=auth_headers,
    )
    assert approve_res.status_code == 400
    assert "No formulated complaint draft found" in approve_res.json()["detail"]


def test_case_approve_checksum_mismatch(client, auth_headers, test_engine):
    """POST /api/v1/cases/{case_id}/approve should reject with 409 if checksum does not match."""
    from app.modules.complaints.models import Complaint, ComplaintStatus

    case_res = client.post(
        "/api/v1/cases",
        json={"title": "Draft Case", "service_type": "grievance"},
        headers=auth_headers,
    )
    case_id = uuid.UUID(case_res.json()["id"])
    user_id = uuid.UUID(case_res.json()["user_id"])

    expected_hash = "b" * 64
    with Session(test_engine) as db:
        c = Complaint(
            case_id=case_id,
            user_id=user_id,
            description_original="स्ट्रीटलाइट बंद है",
            description_draft="सेवा में, नोडल अधिकारी...",
            payload_checksum_sha256=expected_hash,
            status=ComplaintStatus.AWAITING_APPROVAL,
        )
        db.add(c)
        db.commit()

    wrong_hash = "c" * 64
    approve_res = client.post(
        f"/api/v1/cases/{case_id}/approve",
        json={"payload_checksum_sha256": wrong_hash},
        headers=auth_headers,
    )
    assert approve_res.status_code == 409
    assert "Payload checksum mismatch" in approve_res.json()["detail"]


def test_case_approve_success_and_dispatch(client, auth_headers, test_engine):
    """Complete Human-In-The-Loop flow: draft formulated, checksum verified, approved, dispatched."""
    from app.agents.service import execute_agentic_case_turn
    from app.modules.complaints.models import Complaint, ComplaintStatus

    case_res = client.post(
        "/api/v1/cases",
        json={"title": "Streetlight Issue", "service_type": "grievance"},
        headers=auth_headers,
    )
    case_id = uuid.UUID(case_res.json()["id"])
    user_id = uuid.UUID(case_res.json()["user_id"])

    with Session(test_engine) as db:
        user = db.get(User, user_id)
        # Execute turn with complete complaint details to generate formulated draft & checksum
        turn1 = execute_agentic_case_turn(
            db=db,
            user=user,
            case_id=case_id,
            user_input="स्ट्रीटलाइट खराब है मालवीय नगर वार्ड 74",
        )
        assert turn1["requires_approval"] is True
        approval_hash = turn1["approval_hash"]
        assert approval_hash is not None

    # Call approval gateway endpoint with verified checksum
    approve_res = client.post(
        f"/api/v1/cases/{case_id}/approve",
        json={
            "payload_checksum_sha256": approval_hash,
            "notes": "Verified at site location",
        },
        headers=auth_headers,
    )
    assert approve_res.status_code == 200
    data = approve_res.json()
    assert data["approved"] is True
    assert data["status"] == "submitted"
    assert data["external_grievance_id"] is not None
    assert "JMC" in data["external_grievance_id"] or "SAM" in data["external_grievance_id"] or "RJ" in data["external_grievance_id"]
    assert data["payload_checksum_sha256"] == approval_hash

    # Verify database state has transitioned to submitted with timestamps
    with Session(test_engine) as db:
        complaint = db.scalar(select(Complaint).where(Complaint.case_id == case_id))
        assert complaint is not None
        assert complaint.status == ComplaintStatus.SUBMITTED
        assert complaint.approved_at is not None
        assert complaint.submitted_at is not None
        assert complaint.external_grievance_id == data["external_grievance_id"]


def test_delete_case_clears_chat_and_complaint_data(client, auth_headers: dict):
    """DELETE /api/v1/cases/{case_id} removes the chat, messages, and complaint from the account."""
    create_res = client.post(
        "/api/v1/cases",
        json={"title": "Disposable Chat", "service_type": "streetlight"},
        headers=auth_headers,
    )
    assert create_res.status_code == 201
    case_id = create_res.json()["id"]

    msg_res = client.post(
        f"/api/v1/cases/{case_id}/messages",
        json={"content": "Temporary citizen message"},
        headers=auth_headers,
    )
    assert msg_res.status_code == 201

    del_res = client.delete(f"/api/v1/cases/{case_id}", headers=auth_headers)
    assert del_res.status_code == 204

    get_res = client.get(f"/api/v1/cases/{case_id}", headers=auth_headers)
    assert get_res.status_code == 404

    list_res = client.get("/api/v1/cases", headers=auth_headers)
    assert all(item["id"] != case_id for item in list_res.json())

