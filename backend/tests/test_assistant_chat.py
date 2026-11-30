"""Integration tests for JanSaarthi Citizen AI Assistant."""

from fastapi.testclient import TestClient


def create_test_case(client: TestClient, auth_headers: dict) -> str:
    """Helper to create a test case and return its ID."""
    response = client.post(
        "/api/v1/cases",
        headers=auth_headers,
        json={
            "title": "Streetlight Issue Case",
            "service_type": "Municipal Grievance",
            "description": "Citizen reporting infrastructure issue",
        },
    )
    assert response.status_code == 201
    return response.json()["id"]


def test_assistant_informational_turn(client: TestClient, auth_headers: dict):
    case_id = create_test_case(client, auth_headers)

    payload = {
        "message": "What is the official timeline and procedure to repair a broken streetlight in Jaipur?",
        "language": "en",
    }
    response = client.post(
        f"/api/v1/cases/{case_id}/chat",
        headers=auth_headers,
        json=payload,
    )
    assert response.status_code == 200

    data = response.json()
    assert data["intent"] == "informational"
    assert data["action_required"] == "none"
    assert data["complaint_draft"] is None
    assert len(data["citations"]) > 0
    assert "3 working days" in data["reply"] or "72 hours" in data["reply"]

    # Verify messages saved to database
    msg_res = client.get(f"/api/v1/cases/{case_id}/messages", headers=auth_headers)
    assert msg_res.status_code == 200
    messages = msg_res.json()
    assert len(messages) == 2  # 1 user + 1 assistant
    assert messages[0]["content"] == payload["message"]
    assert messages[1]["content"] == data["reply"]


def test_assistant_single_turn_grievance_complete(
    client: TestClient, auth_headers: dict
):
    case_id = create_test_case(client, auth_headers)

    payload = {
        "message": "The street light in front of House 42, Sector 3, Mansarovar Ward 24 has been broken and dark for 3 days.",
        "language": "en",
    }
    response = client.post(
        f"/api/v1/cases/{case_id}/chat",
        headers=auth_headers,
        json=payload,
    )
    assert response.status_code == 200

    data = response.json()
    assert data["intent"] == "grievance_filing"
    assert data["action_required"] == "review_and_approve"

    draft = data["complaint_draft"]
    assert draft is not None
    assert draft["category"] == "street_lighting"
    assert draft["is_complete"] is True
    assert draft["location_ward"] == "Ward 24"
    assert "Mansarovar" in draft["location_address"]
    assert "Public Lighting Wing" in draft["authority_name"]
    assert draft["expected_resolution_days"] == 3
    assert draft["status"] == "draft"

    # Verify complaint in database
    comp_res = client.get(f"/api/v1/complaints/{draft['id']}", headers=auth_headers)
    assert comp_res.status_code == 200
    assert comp_res.json()["status"] == "draft"


def test_assistant_multi_turn_grievance_dialogue(
    client: TestClient, auth_headers: dict
):
    case_id = create_test_case(client, auth_headers)

    # Turn 1: User reports broken light without location/ward
    turn_1 = client.post(
        f"/api/v1/cases/{case_id}/chat",
        headers=auth_headers,
        json={"message": "The streetlight is broken and sparking.", "language": "en"},
    )
    assert turn_1.status_code == 200
    data_1 = turn_1.json()
    assert data_1["intent"] == "grievance_filing"
    assert data_1["action_required"] == "provide_clarification"
    assert data_1["complaint_draft"]["is_complete"] is False
    assert "location_ward" in data_1["complaint_draft"]["missing_fields"]
    assert "Ward" in data_1["reply"] or "ward" in data_1["reply"]

    # Turn 2: User provides location details
    turn_2 = client.post(
        f"/api/v1/cases/{case_id}/chat",
        headers=auth_headers,
        json={
            "message": "It is in Mansarovar, Sector 5, Ward 24 near community park.",
            "language": "en",
        },
    )
    assert turn_2.status_code == 200
    data_2 = turn_2.json()
    assert data_2["intent"] == "grievance_filing"
    assert data_2["action_required"] == "review_and_approve"

    draft_2 = data_2["complaint_draft"]
    assert draft_2["is_complete"] is True
    assert draft_2["location_ward"] == "Ward 24"
    assert "Public Lighting Wing" in draft_2["authority_name"]


def test_assistant_sanitation_grievance(client: TestClient, auth_headers: dict):
    case_id = create_test_case(client, auth_headers)

    payload = {
        "message": "There is a huge garbage and trash pile rotting at Mansarovar Ward 24 near Sector 10.",
        "language": "en",
    }
    response = client.post(
        f"/api/v1/cases/{case_id}/chat",
        headers=auth_headers,
        json=payload,
    )
    assert response.status_code == 200

    data = response.json()
    assert data["intent"] == "grievance_filing"
    draft = data["complaint_draft"]
    assert draft is not None
    assert draft["category"] == "sanitation_garbage"
    assert "Health & Sanitation" in draft["authority_name"]
    assert draft["expected_resolution_days"] == 1


def test_assistant_out_of_boundary_abstention(
    client: TestClient, auth_headers: dict
):
    case_id = create_test_case(client, auth_headers)

    payload = {
        "message": "Fix the potholes and road damage in Mumbai on Marine Drive.",
        "language": "en",
    }
    response = client.post(
        f"/api/v1/cases/{case_id}/chat",
        headers=auth_headers,
        json=payload,
    )
    assert response.status_code == 200

    data = response.json()
    assert data["intent"] == "unsupported"
    assert data["complaint_draft"] is None
    assert "181" in data["reply"]
    assert "Jaipur" in data["reply"]


def test_assistant_locks_approved_complaint(
    client: TestClient, auth_headers: dict
):
    case_id = create_test_case(client, auth_headers)

    # 1. Create complete draft
    res1 = client.post(
        f"/api/v1/cases/{case_id}/chat",
        headers=auth_headers,
        json={
            "message": "Broken light at Sector 2 Mansarovar Ward 24.",
            "language": "en",
        },
    )
    assert res1.status_code == 200
    complaint_id = res1.json()["complaint_draft"]["id"]

    # 2. Citizen explicitly approves the complaint
    approve_res = client.post(
        f"/api/v1/complaints/{complaint_id}/approve",
        headers=auth_headers,
        json={"notes": "Confirmed by citizen"},
    )
    assert approve_res.status_code == 200
    assert approve_res.json()["status"] == "approved"

    # 3. Subsequent chat attempts are informed that complaint is locked
    res2 = client.post(
        f"/api/v1/cases/{case_id}/chat",
        headers=auth_headers,
        json={"message": "Also change it to Ward 50.", "language": "en"},
    )
    assert res2.status_code == 200
    data2 = res2.json()
    assert data2["intent"] == "already_approved"
    assert "locked" in data2["reply"].lower()
    assert data2["complaint_draft"]["status"] == "approved"


def test_assistant_unauthorized_case_isolation(
    client: TestClient, auth_headers: dict
):
    # User A creates case
    case_id = create_test_case(client, auth_headers)

    # User B logs in
    client.post(
        "/api/v1/auth/register",
        json={
            "full_name": "Second User",
            "email": "seconduser@example.com",
            "password": "password123",
        },
    )
    login_b = client.post(
        "/api/v1/auth/login",
        json={"email": "seconduser@example.com", "password": "password123"},
    )
    token_b = login_b.json()["access_token"]
    headers_b = {"Authorization": f"Bearer {token_b}"}

    # User B attempts to chat in User A's case -> 404
    res = client.post(
        f"/api/v1/cases/{case_id}/chat",
        headers=headers_b,
        json={"message": "Can I see this case?"},
    )
    assert res.status_code == 404
    assert res.json()["detail"] == "Case not found"


def test_assistant_hindi_grievance(client: TestClient, auth_headers: dict):
    case_id = create_test_case(client, auth_headers)

    payload = {
        "message": "मानसरोवर वार्ड 24 में खंभा नंबर JP-42 की स्ट्रीट लाइट खराब है।",
        "language": "hi",
    }
    response = client.post(
        f"/api/v1/cases/{case_id}/chat",
        headers=auth_headers,
        json=payload,
    )
    assert response.status_code == 200

    data = response.json()
    assert data["intent"] == "grievance_filing"
    assert data["action_required"] == "review_and_approve"
    assert "प्रारूप तैयार" in data["reply"] or "शिकायत" in data["reply"]

    draft = data["complaint_draft"]
    assert draft["is_complete"] is True
    assert draft["location_ward"] == "Ward 24"
    assert "Public Lighting" in draft["authority_name"]


def test_assistant_road_pothole_grievance(
    client: TestClient, auth_headers: dict
):
    case_id = create_test_case(client, auth_headers)

    payload = {
        "message": "Deep potholes on the main colony road in Mansarovar Ward 24 near Sector 8.",
        "language": "en",
    }
    response = client.post(
        f"/api/v1/cases/{case_id}/chat",
        headers=auth_headers,
        json=payload,
    )
    assert response.status_code == 200

    data = response.json()
    assert data["intent"] == "grievance_filing"
    draft = data["complaint_draft"]
    assert draft["category"] == "road_defects"
    assert "Civil Engineering" in draft["authority_name"]
    assert draft["expected_resolution_days"] == 7


def test_assistant_drainage_waterlogging_grievance(
    client: TestClient, auth_headers: dict
):
    case_id = create_test_case(client, auth_headers)

    payload = {
        "message": "Choked drain causing severe street waterlogging at Mansarovar Ward 24.",
        "language": "en",
    }
    response = client.post(
        f"/api/v1/cases/{case_id}/chat",
        headers=auth_headers,
        json=payload,
    )
    assert response.status_code == 200

    data = response.json()
    assert data["intent"] == "grievance_filing"
    draft = data["complaint_draft"]
    assert draft["category"] == "drainage_waterlogging"
    assert "Sewerage & Drainage" in draft["authority_name"]
    assert draft["expected_resolution_days"] == 2


def test_assistant_chat_extra_fields_rejected(
    client: TestClient, auth_headers: dict
):
    case_id = create_test_case(client, auth_headers)

    response = client.post(
        f"/api/v1/cases/{case_id}/chat",
        headers=auth_headers,
        json={"message": "Hello", "malicious_field": "hacked"},
    )
    assert response.status_code == 422


def test_offer_proof_prompts_before_drafting_and_proceeds_on_no(
    client: TestClient, auth_headers: dict
):
    """When offer_proof=True and details are complete, ask for proof (boosting priority) and draft if declined."""
    case_id = create_test_case(client, auth_headers)

    turn1 = client.post(
        f"/api/v1/cases/{case_id}/chat",
        headers=auth_headers,
        json={
            "message": "Streetlight not working near Shipra Path in Mansarovar Ward 24.",
            "language": "en",
            "offer_proof": True,
        },
    )
    assert turn1.status_code == 200
    data1 = turn1.json()
    assert data1["next_step"] == "wait_for_proof"
    assert "priority" in data1["reply"].lower()
    assert data1["complaint_draft"] is None or data1["complaint_draft"]["is_complete"] is False

    turn2 = client.post(
        f"/api/v1/cases/{case_id}/chat",
        headers=auth_headers,
        json={
            "message": "No, proceed without photo",
            "language": "en",
            "offer_proof": True,
        },
    )
    assert turn2.status_code == 200
    data2 = turn2.json()
    assert data2["next_step"] != "wait_for_proof"
    assert data2["complaint_draft"] is not None
    assert data2["complaint_draft"]["is_complete"] is True
    assert data2["action_required"] == "review_and_approve"
