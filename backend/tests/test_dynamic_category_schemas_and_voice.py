"""Tests for schema-driven per-category dynamic intake, portal payloads, and voice TTS metadata."""

import io
import uuid
from unittest.mock import patch

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.modules.complaints.models import Complaint
from app.modules.dispatch.adapters import JaipurSamadhanAdapter
from app.modules.voice.schemas import VoiceTranscriptionResponse


def _create_case(client: TestClient, auth_headers: dict, title: str = "Dynamic Test") -> str:
    res = client.post(
        "/api/v1/cases",
        headers=auth_headers,
        json={"title": title, "service_type": "Municipal Grievance"},
    )
    assert res.status_code == 201
    return res.json()["id"]


def test_water_supply_requires_domain_specific_field_and_maps_portal_payload(
    client: TestClient, auth_headers: dict, test_engine
):
    case_id = _create_case(client, auth_headers, "Water Supply Case")

    # Turn 1: Water issue with address & ward, but missing domain-specific supply_issue_type
    turn1 = client.post(
        f"/api/v1/cases/{case_id}/chat",
        headers=auth_headers,
        json={"message": "Water problem in Mansarovar Ward 24", "language": "en"},
    )
    assert turn1.status_code == 200
    d1 = turn1.json()
    assert d1["action_required"] == "provide_clarification"
    assert d1["complaint_draft"]["category"] == "water_supply"
    assert "supply_issue_type" in d1["complaint_draft"]["missing_fields"]
    assert d1["complaint_draft"]["is_complete"] is False
    assert "water supply issue" in d1["reply"].lower()

    # Turn 2: Citizen answers category-specific question + consumer ID
    turn2 = client.post(
        f"/api/v1/cases/{case_id}/chat",
        headers=auth_headers,
        json={
            "message": "Contaminated dirty water coming from tap, consumer no PHED-9942",
            "language": "en",
        },
    )
    assert turn2.status_code == 200
    d2 = turn2.json()
    assert d2["action_required"] == "review_and_approve"
    draft = d2["complaint_draft"]
    assert draft["is_complete"] is True
    assert "PHED" in draft["authority_name"]
    assert draft["expected_resolution_days"] == 2
    assert "Contaminated / Dirty Water" in draft["draft_description"]
    assert "PHED-9942" in draft["draft_description"]

    field_map = {f["key"]: f["value"] for f in draft["structured_fields"]}
    assert field_map["supply_issue_type"] == "Contaminated / Dirty Water"
    assert field_map["consumer_number"] == "PHED-9942"

    # Verify DB structured_payload and adapter portal payload mapping
    with Session(test_engine) as db:
        comp = db.get(Complaint, uuid.UUID(draft["id"]))
        assert comp is not None
        assert comp.structured_payload is not None
        assert comp.structured_payload["supply_issue_type"] == "Contaminated / Dirty Water"
        portal_payload = JaipurSamadhanAdapter().build_portal_payload(comp)
        assert portal_payload["wing"] == "PHED Water Supply"
        assert portal_payload["supply_issue_type"] == "Contaminated / Dirty Water"
        assert portal_payload["consumer_number"] == "PHED-9942"


def test_lighting_captures_electrical_slots_and_portal_payload(
    client: TestClient, auth_headers: dict, test_engine
):
    case_id = _create_case(client, auth_headers, "Electrical Case")
    res = client.post(
        f"/api/v1/cases/{case_id}/chat",
        headers=auth_headers,
        json={
            "message": "Sparking live wire on streetlight pole JP-505 at Sector 3 Mansarovar Ward 24 for 2 days",
            "language": "en",
        },
    )
    assert res.status_code == 200
    draft = res.json()["complaint_draft"]
    assert draft["is_complete"] is True
    assert draft["category"] == "street_lighting"

    field_map = {f["key"]: f["value"] for f in draft["structured_fields"]}
    assert field_map["pole_number"] == "JP-505"
    assert field_map["fault_type"] == "Sparking / Live Wire Hazard"
    assert field_map["outage_duration"] == "2 days"

    with Session(test_engine) as db:
        comp = db.get(Complaint, uuid.UUID(draft["id"]))
        assert comp is not None
        portal_payload = JaipurSamadhanAdapter().build_portal_payload(comp)
        assert portal_payload["wing"] == "Public Lighting"
        assert portal_payload["pole_number"] == "JP-505"
        assert portal_payload["fault_type"] == "Sparking / Live Wire Hazard"


def test_voice_turn_returns_tts_locale_tag_and_structured_fields(
    client: TestClient, auth_headers: dict
):
    case_id = _create_case(client, auth_headers, "Voice TTS Case")
    mock_transcription = VoiceTranscriptionResponse(
        transcript="मानसरोवर वार्ड 24 में स्ट्रीट लाइट खंभा JP-77 खराब है",
        language="hi",
        language_probability=0.97,
        duration_seconds=3.2,
        is_silent=False,
    )

    with patch(
        "app.modules.voice.router.transcribe_audio_file",
        return_value=mock_transcription,
    ):
        res = client.post(
            f"/api/v1/cases/{case_id}/voice-turn",
            headers=auth_headers,
            files={"audio_file": ("voice.wav", io.BytesIO(b"RIFF....WAVE"), "audio/wav")},
        )

    assert res.status_code == 200
    data = res.json()
    assert data["detected_language"] == "hi"
    assert data["speech_lang_tag"] == "hi-IN"
    assert data["requires_approval"] is True
    assert data["expected_days"] == 3
    assert any(f["key"] == "pole_number" and f["value"] == "JP-77" for f in data["structured_fields"])
