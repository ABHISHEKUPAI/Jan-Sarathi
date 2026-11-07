def create_test_case(client, auth_headers):
    response = client.post(
        "/api/v1/cases",
        json={
            "title": "Building Permission",
            "service_type": "building_permission",
        },
        headers=auth_headers,
    )

    assert response.status_code == 201

    return response.json()["id"]


def test_create_message(client, auth_headers):
    case_id = create_test_case(client, auth_headers)

    response = client.post(
        f"/api/v1/cases/{case_id}/messages",
        json={
            "content": "What documents are required for this application?"
        },
        headers=auth_headers,
    )

    assert response.status_code == 201

    data = response.json()

    assert data["case_id"] == case_id
    assert data["content"] == (
        "What documents are required for this application?"
    )
    assert "id" in data
    assert "created_at" in data


def test_get_messages(client, auth_headers):
    case_id = create_test_case(client, auth_headers)

    client.post(
        f"/api/v1/cases/{case_id}/messages",
        json={"content": "First question"},
        headers=auth_headers,
    )

    client.post(
        f"/api/v1/cases/{case_id}/messages",
        json={"content": "Second question"},
        headers=auth_headers,
    )

    response = client.get(
        f"/api/v1/cases/{case_id}/messages",
        headers=auth_headers,
    )

    assert response.status_code == 200

    messages = response.json()

    assert len(messages) == 2

    assert {message["content"] for message in messages} == {
        "First question",
        "Second question",
    }


def test_get_messages_for_case_without_messages(client, auth_headers):
    case_id = create_test_case(client, auth_headers)

    response = client.get(
        f"/api/v1/cases/{case_id}/messages",
        headers=auth_headers,
    )

    assert response.status_code == 200
    assert response.json() == []


def test_unauthenticated_message_requests(client):
    fake_case_id = "00000000-0000-0000-0000-000000000000"

    # Unauthenticated create message
    post_res = client.post(
        f"/api/v1/cases/{fake_case_id}/messages",
        json={"content": "Hello unauthenticated"},
    )
    assert post_res.status_code == 401

    # Unauthenticated get messages
    get_res = client.get(
        f"/api/v1/cases/{fake_case_id}/messages",
    )
    assert get_res.status_code == 401


def test_create_message_for_nonexistent_case(client, auth_headers):
    response = client.post(
        "/api/v1/cases/00000000-0000-0000-0000-000000000000/messages",
        json={"content": "Hello"},
        headers=auth_headers,
    )

    assert response.status_code == 404
    assert response.json()["detail"] == "Case not found"


def test_message_cannot_be_empty(client, auth_headers):
    case_id = create_test_case(client, auth_headers)

    response = client.post(
        f"/api/v1/cases/{case_id}/messages",
        json={"content": "   "},
        headers=auth_headers,
    )

    assert response.status_code == 422


def test_cross_user_message_isolation(client):
    # 1. Register User A
    client.post(
        "/api/v1/auth/register",
        json={
            "full_name": "User Alpha",
            "email": "msg_alpha@example.com",
            "password": "Password123Alpha",
        },
    )
    token_a = client.post(
        "/api/v1/auth/login",
        json={
            "email": "msg_alpha@example.com",
            "password": "Password123Alpha",
        },
    ).json()["access_token"]
    headers_a = {"Authorization": f"Bearer {token_a}"}

    # 2. Register User B
    client.post(
        "/api/v1/auth/register",
        json={
            "full_name": "User Beta",
            "email": "msg_beta@example.com",
            "password": "Password123Beta",
        },
    )
    token_b = client.post(
        "/api/v1/auth/login",
        json={
            "email": "msg_beta@example.com",
            "password": "Password123Beta",
        },
    ).json()["access_token"]
    headers_b = {"Authorization": f"Bearer {token_b}"}

    # 3. User A creates a case and posts a message
    case_a_id = create_test_case(client, headers_a)
    client.post(
        f"/api/v1/cases/{case_a_id}/messages",
        json={"content": "Alpha confidential message"},
        headers=headers_a,
    )

    # 4. User B attempts to read User A's case messages -> 404
    read_res = client.get(
        f"/api/v1/cases/{case_a_id}/messages",
        headers=headers_b,
    )
    assert read_res.status_code == 404
    assert read_res.json()["detail"] == "Case not found"

    # 5. User B attempts to post message to User A's case -> 404
    write_res = client.post(
        f"/api/v1/cases/{case_a_id}/messages",
        json={"content": "Beta intrusion attempt"},
        headers=headers_b,
    )
    assert write_res.status_code == 404
    assert write_res.json()["detail"] == "Case not found"
