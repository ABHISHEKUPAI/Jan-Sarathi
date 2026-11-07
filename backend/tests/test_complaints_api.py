import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.modules.cases.models import Case
from app.modules.complaints.models import Complaint


def create_case(client, auth_headers):
    response = client.post(
        "/api/v1/cases",
        json={
            "title": "Broken Streetlight",
            "service_type": "street_lighting",
            "description": "Streetlight pole 42 is broken.",
        },
        headers=auth_headers,
    )
    assert response.status_code == 201
    return response.json()["id"]


def create_user_token(client, email, name="Citizen"):
    client.post(
        "/api/v1/auth/register",
        json={
            "full_name": name,
            "email": email,
            "password": "SecurePassword123",
        },
    )
    login_res = client.post(
        "/api/v1/auth/login",
        json={
            "email": email,
            "password": "SecurePassword123",
        },
    )
    assert login_res.status_code == 200
    token = login_res.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def test_create_complaint(client, auth_headers):
    case_id = create_case(client, auth_headers)

    response = client.post(
        "/api/v1/complaints",
        json={
            "case_id": case_id,
            "category": "street_lighting",
            "description_original": "Pole 42 has been non-functional for 10 days.",
            "location_address": "Tonk Road near Gopalpura flyover, Jaipur",
            "location_ward": "Ward 24",
        },
        headers=auth_headers,
    )

    assert response.status_code == 201
    data = response.json()

    assert data["case_id"] == case_id
    assert data["category"] == "street_lighting"
    assert data["description_original"] == "Pole 42 has been non-functional for 10 days."
    assert data["description_draft"] == "Pole 42 has been non-functional for 10 days."
    assert data["location_address"] == "Tonk Road near Gopalpura flyover, Jaipur"
    assert data["location_ward"] == "Ward 24"
    assert data["status"] == "draft"
    assert data["approved_at"] is None
    assert "id" in data
    assert "user_id" in data
    assert "created_at" in data
    assert "updated_at" in data


def test_create_complaint_for_nonexistent_case(client, auth_headers):
    fake_case_id = str(uuid.uuid4())

    response = client.post(
        "/api/v1/complaints",
        json={
            "case_id": fake_case_id,
            "description_original": "Potholes on road.",
        },
        headers=auth_headers,
    )

    assert response.status_code == 404
    assert response.json()["detail"] == "Case not found"


def test_create_complaint_for_other_user_case(client, auth_headers):
    # User A creates a case
    case_a_id = create_case(client, auth_headers)

    # User B tries to link a complaint to User A's case
    headers_b = create_user_token(client, "user_b_comp@example.com", "User B")

    response = client.post(
        "/api/v1/complaints",
        json={
            "case_id": case_a_id,
            "description_original": "Intrusion attempt.",
        },
        headers=headers_b,
    )

    # Returns 404 to avoid leaking whether case exists
    assert response.status_code == 404
    assert response.json()["detail"] == "Case not found"


def test_unauthenticated_complaints_endpoints(client):
    fake_id = str(uuid.uuid4())

    assert client.post("/api/v1/complaints", json={"case_id": fake_id, "description_original": "x"}).status_code == 401
    assert client.get("/api/v1/complaints").status_code == 401
    assert client.get(f"/api/v1/complaints/{fake_id}").status_code == 401
    assert client.patch(f"/api/v1/complaints/{fake_id}", json={"category": "y"}).status_code == 401
    assert client.post(f"/api/v1/complaints/{fake_id}/approve").status_code == 401


def test_get_complaint(client, auth_headers):
    case_id = create_case(client, auth_headers)

    create_res = client.post(
        "/api/v1/complaints",
        json={
            "case_id": case_id,
            "category": "sanitation",
            "description_original": "Garbage dump accumulation.",
        },
        headers=auth_headers,
    )
    complaint_id = create_res.json()["id"]

    get_res = client.get(
        f"/api/v1/complaints/{complaint_id}",
        headers=auth_headers,
    )

    assert get_res.status_code == 200
    assert get_res.json()["id"] == complaint_id
    assert get_res.json()["category"] == "sanitation"


def test_get_complaint_nonexistent_and_other_user(client, auth_headers):
    case_id = create_case(client, auth_headers)
    create_res = client.post(
        "/api/v1/complaints",
        json={
            "case_id": case_id,
            "description_original": "Garbage dump.",
        },
        headers=auth_headers,
    )
    complaint_id = create_res.json()["id"]

    # User B attempts to get User A's complaint
    headers_b = create_user_token(client, "user_b_fetch@example.com", "User B")
    res_b = client.get(
        f"/api/v1/complaints/{complaint_id}",
        headers=headers_b,
    )
    assert res_b.status_code == 404
    assert res_b.json()["detail"] == "Complaint not found"

    # Nonexistent complaint
    fake_id = str(uuid.uuid4())
    assert client.get(f"/api/v1/complaints/{fake_id}", headers=auth_headers).status_code == 404


def test_list_complaints_isolation(client, auth_headers):
    case_a_id = create_case(client, auth_headers)

    # User A creates 2 complaints
    client.post(
        "/api/v1/complaints",
        json={"case_id": case_a_id, "description_original": "Alpha complaint 1"},
        headers=auth_headers,
    )
    client.post(
        "/api/v1/complaints",
        json={"case_id": case_a_id, "description_original": "Alpha complaint 2"},
        headers=auth_headers,
    )

    # User B creates 1 complaint
    headers_b = create_user_token(client, "user_b_list@example.com", "User B")
    case_b_id = create_case(client, headers_b)
    client.post(
        "/api/v1/complaints",
        json={"case_id": case_b_id, "description_original": "Beta complaint 1"},
        headers=headers_b,
    )

    # User A sees only 2 complaints
    res_a = client.get("/api/v1/complaints", headers=auth_headers)
    assert res_a.status_code == 200
    complaints_a = res_a.json()
    assert len(complaints_a) == 2
    assert {c["description_original"] for c in complaints_a} == {
        "Alpha complaint 1",
        "Alpha complaint 2",
    }

    # User B sees only 1 complaint
    res_b = client.get("/api/v1/complaints", headers=headers_b)
    assert res_b.status_code == 200
    complaints_b = res_b.json()
    assert len(complaints_b) == 1
    assert complaints_b[0]["description_original"] == "Beta complaint 1"

    # Filter by case_id
    filtered = client.get(f"/api/v1/complaints?case_id={case_a_id}", headers=auth_headers)
    assert filtered.status_code == 200
    assert len(filtered.json()) == 2


def test_update_complaint(client, auth_headers):
    case_id = create_case(client, auth_headers)

    create_res = client.post(
        "/api/v1/complaints",
        json={
            "case_id": case_id,
            "description_original": "Pothole on Main Street",
        },
        headers=auth_headers,
    )
    complaint_id = create_res.json()["id"]

    patch_res = client.patch(
        f"/api/v1/complaints/{complaint_id}",
        json={
            "category": "road_maintenance",
            "description_draft": "Severe road cavity near intersection.",
            "location_address": "Main Street, Block B",
            "location_ward": "Ward 12",
        },
        headers=auth_headers,
    )

    assert patch_res.status_code == 200
    updated = patch_res.json()
    assert updated["category"] == "road_maintenance"
    assert updated["description_draft"] == "Severe road cavity near intersection."
    assert updated["location_address"] == "Main Street, Block B"
    assert updated["location_ward"] == "Ward 12"
    assert updated["description_original"] == "Pothole on Main Street"  # Original preserved


def test_cannot_tamper_ownership_via_patch(client, auth_headers):
    case_id = create_case(client, auth_headers)
    create_res = client.post(
        "/api/v1/complaints",
        json={"case_id": case_id, "description_original": "Test"},
        headers=auth_headers,
    )
    complaint_id = create_res.json()["id"]

    patch_res = client.patch(
        f"/api/v1/complaints/{complaint_id}",
        json={"user_id": str(uuid.uuid4())},
        headers=auth_headers,
    )
    assert patch_res.status_code == 422


def test_approve_complaint(client, auth_headers):
    case_id = create_case(client, auth_headers)
    create_res = client.post(
        "/api/v1/complaints",
        json={
            "case_id": case_id,
            "category": "drainage",
            "description_original": "Drain blocked causing waterlogging.",
        },
        headers=auth_headers,
    )
    complaint_id = create_res.json()["id"]

    # Citizen approves the draft
    approve_res = client.post(
        f"/api/v1/complaints/{complaint_id}/approve",
        json={"notes": "Reviewed and confirmed factual accuracy."},
        headers=auth_headers,
    )

    assert approve_res.status_code == 200
    approved_data = approve_res.json()
    assert approved_data["status"] == "approved"
    assert approved_data["approved_at"] is not None

    # Idempotent re-approval
    reapprove_res = client.post(
        f"/api/v1/complaints/{complaint_id}/approve",
        headers=auth_headers,
    )
    assert reapprove_res.status_code == 200
    assert reapprove_res.json()["status"] == "approved"

    # Cannot modify an approved complaint
    cannot_patch = client.patch(
        f"/api/v1/complaints/{complaint_id}",
        json={"category": "new_category"},
        headers=auth_headers,
    )
    assert cannot_patch.status_code == 400
    assert "Cannot modify" in cannot_patch.json()["detail"]


def test_cascade_delete_complaint_when_case_deleted(client, auth_headers, test_engine):
    case_id = create_case(client, auth_headers)
    create_res = client.post(
        "/api/v1/complaints",
        json={"case_id": case_id, "description_original": "To be cascaded."},
        headers=auth_headers,
    )
    complaint_id = create_res.json()["id"]

    with Session(test_engine) as db:
        case = db.scalar(select(Case).where(Case.id == uuid.UUID(case_id)))
        assert case is not None
        db.delete(case)
        db.commit()

        # Complaint should be gone via ON DELETE CASCADE
        complaint = db.scalar(select(Complaint).where(Complaint.id == uuid.UUID(complaint_id)))
        assert complaint is None
