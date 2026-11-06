
def test_create_case(client):
    response = client.post(
        "/api/v1/cases",
        json={
            "title": "Apply for building permission",
            "service_type": "building_permission",
            "description": "Residential construction",
        },
    )

    assert response.status_code == 201

    data = response.json()

    assert data["title"] == "Apply for building permission"
    assert data["service_type"] == "building_permission"
    assert data["description"] == "Residential construction"
    assert data["status"] == "draft"
    assert "id" in data
    assert "created_at" in data
    assert "updated_at" in data


def test_get_case(client):
    # First create a case.
    create_response = client.post(
        "/api/v1/cases",
        json={
            "title": "Apply for water connection",
            "service_type": "water_connection",
        },
    )

    case_id = create_response.json()["id"]

    # Now retrieve that case.
    response = client.get(f"/api/v1/cases/{case_id}")

    assert response.status_code == 200
    assert response.json()["id"] == case_id
    assert response.json()["title"] == "Apply for water connection"


def test_get_nonexistent_case(client):
    response = client.get(
        "/api/v1/cases/00000000-0000-0000-0000-000000000000"
    )

    assert response.status_code == 404


def test_get_cases(client):
    # Create two cases.
    client.post(
        "/api/v1/cases",
        json={
            "title": "Building permission",
            "service_type": "building_permission",
        },
    )

    client.post(
        "/api/v1/cases",
        json={
            "title": "Water connection",
            "service_type": "water_connection",
        },
    )

    # Retrieve all cases.
    response = client.get("/api/v1/cases")

    assert response.status_code == 200

    data = response.json()

    assert len(data) == 2
    assert {case["title"] for case in data} == {
        "Building permission",
        "Water connection",
    }

def test_update_case(client):
    # Create a case first.
    create_response = client.post(
        "/api/v1/cases",
        json={
            "title": "Building Permission",
            "service_type": "building_permission",
            "description": "Initial description",
        },
    )

    case_id = create_response.json()["id"]

    # Update the case.
    response = client.patch(
        f"/api/v1/cases/{case_id}",
        json={
            "title": "Updated Building Permission",
            "status": "in_progress",
        },
    )

    assert response.status_code == 200

    data = response.json()

    assert data["title"] == "Updated Building Permission"
    assert data["status"] == "in_progress"

    # Unmodified fields should retain their original values.
    assert data["description"] == "Initial description"


def test_update_case_with_invalid_title(client):
    create_response = client.post(
        "/api/v1/cases",
        json={
            "title": "Building Permission",
            "service_type": "building_permission",
        },
    )

    case_id = create_response.json()["id"]

    response = client.patch(
        f"/api/v1/cases/{case_id}",
        json={"title": ""},
    )

    assert response.status_code == 422


def test_update_nonexistent_case(client):
    response = client.patch(
        "/api/v1/cases/00000000-0000-0000-0000-000000000000",
        json={"title": "Updated title"},
    )

    assert response.status_code == 404
