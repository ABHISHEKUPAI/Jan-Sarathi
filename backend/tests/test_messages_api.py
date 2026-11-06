
def create_test_case(client):
    response = client.post(
        "/api/v1/cases",
        json={
            "title": "Building Permission",
            "service_type": "building_permission",
        },
    )

    assert response.status_code == 201

    return response.json()["id"]


def test_create_message(client):
    case_id = create_test_case(client)

    response = client.post(
        f"/api/v1/cases/{case_id}/messages",
        json={
            "content": "What documents are required for this application?"
        },
    )

    assert response.status_code == 201

    data = response.json()

    assert data["case_id"] == case_id
    assert data["content"] == (
        "What documents are required for this application?"
    )
    assert "id" in data
    assert "created_at" in data


def test_get_messages(client):
    case_id = create_test_case(client)

    # Create two messages.
    client.post(
        f"/api/v1/cases/{case_id}/messages",
        json={"content": "First question"},
    )

    client.post(
        f"/api/v1/cases/{case_id}/messages",
        json={"content": "Second question"},
    )

    # Retrieve all messages belonging to this case.
    response = client.get(
        f"/api/v1/cases/{case_id}/messages"
    )

    assert response.status_code == 200

    messages = response.json()

    assert len(messages) == 2

    assert {message["content"] for message in messages} == {
        "First question",
        "Second question",
    }


def test_get_messages_for_case_without_messages(client):
    case_id = create_test_case(client)

    response = client.get(
        f"/api/v1/cases/{case_id}/messages"
    )

    assert response.status_code == 200
    assert response.json() == []


def test_create_message_for_nonexistent_case(client):
    response = client.post(
        "/api/v1/cases/00000000-0000-0000-0000-000000000000/messages",
        json={"content": "Hello"},
    )

    assert response.status_code == 404


def test_message_cannot_be_empty(client):
    case_id = create_test_case(client)

    response = client.post(
        f"/api/v1/cases/{case_id}/messages",
        json={"content": "   "},
    )

    assert response.status_code == 422
