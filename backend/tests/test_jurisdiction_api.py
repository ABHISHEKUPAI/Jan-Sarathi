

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


def test_list_categories(client):
    response = client.get("/api/v1/jurisdiction/categories")
    assert response.status_code == 200

    categories = response.json()
    keys = {c["key"] for c in categories}

    assert "street_lighting" in keys
    assert "sanitation_garbage" in keys
    assert "road_defects" in keys
    assert "drainage_waterlogging" in keys

    # Check SLA and bilingual labels
    lighting = next(c for c in categories if c["key"] == "street_lighting")
    assert lighting["expected_days"] == 3
    assert lighting["name_hi"] == "स्ट्रीट लाइट"
    assert "location_ward" in lighting["required_fields"]


def test_resolve_street_lighting_ward_24(client):
    response = client.post(
        "/api/v1/jurisdiction/resolve",
        json={
            "category": "street_lighting",
            "state": "Rajasthan",
            "district": "Jaipur",
            "ward": "Ward 24",
            "address": "Near Mansarovar Metro Station",
        },
    )

    assert response.status_code == 200
    data = response.json()

    assert data["status"] == "resolved"
    assert data["category"] == "street_lighting"
    assert data["expected_resolution_days"] == 3
    assert "Ward 24" in data["jurisdiction_name"]

    authority = data["authority"]
    assert authority["code"] == "JMC_LIGHTING"
    assert "Public Lighting" in authority["name"]
    assert authority["department"] == "Electrical & Public Lighting"
    assert authority["helpline_phone"] == "0141-2742823"

    channel = data["channel"]
    assert channel["name"] == "Jaipur Samadhan Citizen Portal"
    assert channel["channel_type"] == "citizen_guided"
    assert "samadhan.jaipurmc.org" in channel["url"]
    assert channel["requires_otp"] is True

    assert "location_ward" in data["required_fields"]
    assert "CitizenCharter" in data["source_reference"]


def test_resolve_sanitation_mansarovar_zone(client):
    response = client.post(
        "/api/v1/jurisdiction/resolve",
        json={
            "category": "sanitation_garbage",
            "state": "Rajasthan",
            "district": "Jaipur",
            "zone": "Mansarovar Zone",
        },
    )

    assert response.status_code == 200
    data = response.json()

    assert data["status"] == "resolved"
    assert data["authority"]["code"] == "JMC_SANITATION"
    assert data["expected_resolution_days"] == 1
    assert "Health" in data["authority"]["department"]


def test_resolve_road_defects_jaipur(client):
    response = client.post(
        "/api/v1/jurisdiction/resolve",
        json={
            "category": "road_defects",
            "state": "Rajasthan",
            "district": "Jaipur",
            "address": "MI Road, Jaipur",
        },
    )

    assert response.status_code == 200
    data = response.json()

    assert data["status"] == "resolved"
    assert data["authority"]["code"] == "JMC_CIVIL"
    assert data["expected_resolution_days"] == 7


def test_resolve_drainage_waterlogging(client):
    response = client.post(
        "/api/v1/jurisdiction/resolve",
        json={
            "category": "drainage_waterlogging",
            "state": "Rajasthan",
            "district": "Jaipur",
            "ward": "Ward 42",
        },
    )

    assert response.status_code == 200
    data = response.json()

    assert data["status"] == "resolved"
    assert data["authority"]["code"] == "JMC_DRAINAGE"
    assert data["expected_resolution_days"] == 2


def test_resolve_unsupported_category(client):
    response = client.post(
        "/api/v1/jurisdiction/resolve",
        json={
            "category": "passport_issuance",
            "state": "Rajasthan",
            "district": "Jaipur",
        },
    )

    assert response.status_code == 200
    data = response.json()

    assert data["status"] == "unsupported"
    assert data["authority"] is None
    assert "not supported in the pilot registry" in data["reason"]


def test_resolve_outside_pilot_jurisdiction(client):
    # State outside Rajasthan
    response_outside = client.post(
        "/api/v1/jurisdiction/resolve",
        json={
            "category": "street_lighting",
            "state": "Maharashtra",
            "district": "Mumbai",
        },
    )
    assert response_outside.status_code == 200
    data = response_outside.json()
    assert data["status"] == "unsupported"
    assert "Pilot coverage is currently limited to Jaipur, Rajasthan" in data["reason"]

    # District outside Jaipur
    response_udaipur = client.post(
        "/api/v1/jurisdiction/resolve",
        json={
            "category": "street_lighting",
            "state": "Rajasthan",
            "district": "Udaipur",
        },
    )
    assert response_udaipur.status_code == 200
    assert response_udaipur.json()["status"] == "unsupported"


def test_list_authorities(client):
    response = client.get("/api/v1/jurisdiction/authorities")
    assert response.status_code == 200

    authorities = response.json()
    codes = {a["code"] for a in authorities}

    assert "JMC_LIGHTING" in codes
    assert "JMC_SANITATION" in codes
    assert "JMC_CIVIL" in codes
    assert "JMC_DRAINAGE" in codes


def test_list_jurisdiction_hierarchy(client):
    # Filter by zones
    zones_res = client.get("/api/v1/jurisdiction/tree?level=zone")
    assert zones_res.status_code == 200
    zones = zones_res.json()
    assert len(zones) >= 5
    assert any("Mansarovar" in z["name"] for z in zones)

    # Filter by wards
    wards_res = client.get("/api/v1/jurisdiction/tree?level=ward")
    assert wards_res.status_code == 200
    wards = wards_res.json()
    assert any("Ward 24" in w["name"] for w in wards)


def test_resolve_and_attach_to_complaint(client, auth_headers):
    # 1. Create a case
    case_res = client.post(
        "/api/v1/cases",
        json={
            "title": "Dark Streetlight Pole",
            "service_type": "street_lighting",
        },
        headers=auth_headers,
    )
    case_id = case_res.json()["id"]

    # 2. Create a complaint
    comp_res = client.post(
        "/api/v1/complaints",
        json={
            "case_id": case_id,
            "category": "street_lighting",
            "description_original": "Streetlight pole 42 is not working.",
            "location_ward": "Ward 24",
            "location_address": "Tonk Road, Jaipur",
        },
        headers=auth_headers,
    )
    complaint_id = comp_res.json()["id"]
    assert comp_res.json()["authority_id"] is None
    assert comp_res.json()["channel_id"] is None

    # 3. Resolve and attach authority
    attach_res = client.post(
        f"/api/v1/complaints/{complaint_id}/resolve-authority",
        headers=auth_headers,
    )

    assert attach_res.status_code == 200
    attached_data = attach_res.json()
    assert attached_data["authority_id"] is not None
    assert attached_data["channel_id"] is not None


def test_resolve_and_attach_non_owner_rejected(client, auth_headers):
    # User A creates case & complaint
    case_res = client.post(
        "/api/v1/cases",
        json={"title": "Road Repair", "service_type": "road"},
        headers=auth_headers,
    )
    case_id = case_res.json()["id"]

    comp_res = client.post(
        "/api/v1/complaints",
        json={"case_id": case_id, "category": "road_defects", "description_original": "Potholes"},
        headers=auth_headers,
    )
    complaint_id = comp_res.json()["id"]

    # User B attempts to trigger resolve-authority on User A's complaint
    headers_b = create_user_token(client, "user_b_juris@example.com", "User B")
    res_b = client.post(
        f"/api/v1/complaints/{complaint_id}/resolve-authority",
        headers=headers_b,
    )
    assert res_b.status_code == 404
    assert res_b.json()["detail"] == "Complaint not found"


def test_resolve_and_attach_missing_category_rejected(client, auth_headers):
    case_res = client.post(
        "/api/v1/cases",
        json={"title": "General Query", "service_type": "general"},
        headers=auth_headers,
    )
    case_id = case_res.json()["id"]

    comp_res = client.post(
        "/api/v1/complaints",
        json={"case_id": case_id, "category": None, "description_original": "No category set"},
        headers=auth_headers,
    )
    complaint_id = comp_res.json()["id"]

    res = client.post(
        f"/api/v1/complaints/{complaint_id}/resolve-authority",
        headers=auth_headers,
    )
    assert res.status_code == 400
    assert "Complaint must have a category set" in res.json()["detail"]
