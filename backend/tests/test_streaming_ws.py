"""Tests for WebSocket real-time agent turn streaming."""

import uuid
import pytest
from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect

from app.core.security import create_access_token


def test_ws_connection_unauthenticated(client: TestClient):
    """Connecting to WebSocket without token should disconnect with 1008."""
    fake_case_id = str(uuid.uuid4())
    with pytest.raises(WebSocketDisconnect) as exc:
        with client.websocket_connect(f"/api/v1/ws/cases/{fake_case_id}"):
            pass
    assert exc.value.code == 1008


def test_ws_connection_unauthorized_case(client: TestClient, auth_headers: dict):
    """Connecting to a case owned by another user or nonexistent case should disconnect with 1008."""
    # Extract token
    token = auth_headers["Authorization"].split(" ")[1]
    nonexistent_case = str(uuid.uuid4())

    with pytest.raises(WebSocketDisconnect) as exc:
        with client.websocket_connect(f"/api/v1/ws/cases/{nonexistent_case}?token={token}"):
            pass
    assert exc.value.code == 1008


def test_ws_connect_ack_and_ping_pong(client: TestClient, auth_headers: dict):
    """Valid connection receives connect_ack and responds to ping with pong."""
    token = auth_headers["Authorization"].split(" ")[1]

    # Create a case for this user
    case_res = client.post(
        "/api/v1/cases",
        headers=auth_headers,
        json={"title": "Streaming Test Case", "service_type": "grievance"},
    )
    assert case_res.status_code == 201
    case_id = case_res.json()["id"]

    with client.websocket_connect(f"/api/v1/ws/cases/{case_id}?token={token}") as ws:
        # 1. Receive connect_ack
        ack = ws.receive_json()
        assert ack["event"] == "connect_ack"
        assert ack["data"]["case_id"] == case_id
        assert ack["data"]["status"] == "connected"

        # 2. Send ping
        ws.send_json({"action": "ping"})
        pong = ws.receive_json()
        assert pong["event"] == "pong"


def test_ws_unknown_action(client: TestClient, auth_headers: dict):
    """Sending an invalid action name returns an error event."""
    token = auth_headers["Authorization"].split(" ")[1]

    case_res = client.post(
        "/api/v1/cases",
        headers=auth_headers,
        json={"title": "Action Test Case", "service_type": "grievance"},
    )
    case_id = case_res.json()["id"]

    with client.websocket_connect(f"/api/v1/ws/cases/{case_id}?token={token}") as ws:
        # Consume connect_ack
        ws.receive_json()

        # Send invalid action
        ws.send_json({"action": "fly_to_moon"})
        err = ws.receive_json()
        assert err["event"] == "error"
        assert "Unknown action" in err["data"]["detail"]


def test_ws_send_turn_streams_events(client: TestClient, auth_headers: dict):
    """Sending a turn over WebSocket streams real-time node updates, chunks, and completion."""
    token = auth_headers["Authorization"].split(" ")[1]

    case_res = client.post(
        "/api/v1/cases",
        headers=auth_headers,
        json={"title": "Agent Live Stream Case", "service_type": "grievance"},
    )
    case_id = case_res.json()["id"]

    with client.websocket_connect(f"/api/v1/ws/cases/{case_id}?token={token}") as ws:
        # 1. Consume connect_ack
        ack = ws.receive_json()
        assert ack["event"] == "connect_ack"

        # 2. Trigger send_turn over socket
        ws.send_json({
            "action": "send_turn",
            "text": "स्ट्रीटलाइट खराब है मालवीय नगर वार्ड 74",
        })

        # 3. Collect streaming events
        received_events = []
        node_completed_names = []
        has_message_chunks = False
        turn_completed_data = None

        while True:
            msg = ws.receive_json()
            event_type = msg["event"]
            received_events.append(event_type)

            if event_type == "node_completed":
                node_completed_names.append(msg["data"]["node"])
            elif event_type == "message_chunk":
                has_message_chunks = True
            elif event_type == "turn_completed":
                turn_completed_data = msg["data"]
                break

        # Assert lifecycle events occurred in order
        assert "turn_started" in received_events
        assert "intent_agent" in node_completed_names
        assert "gov_intelligence_agent" in node_completed_names
        assert "formulation_agent" in node_completed_names
        assert has_message_chunks is True
        assert turn_completed_data is not None
        assert turn_completed_data["requires_approval"] is True
        assert turn_completed_data["approval_hash"] is not None
        assert "मालवीय नगर" in turn_completed_data["draft_description"]
