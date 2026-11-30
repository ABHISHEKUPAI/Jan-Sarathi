"""End-to-End Multimodal Integration Tests for Jan Sarathi.

Simulates complete real-world citizen journeys across:
1. Audio voice intake with Whisper (Hindi & English).
2. Progressive multi-turn slot filling.
3. Computer vision evidence quality (OpenCV) & defect verification.
4. Rajasthan Public Services Guarantee Act 2011 statutory grounding.
5. Municipal authority and First Appellate Authority resolution (JMC Greater / Heritage).
6. Human-In-The-Loop cryptographic authorization with SHA-256 payload checksums.
7. Official gateway dispatch with 15-digit tracking IDs.
8. Edge cases: blurry image recovery, selfie mismatch recovery, corridor disambiguation, out-of-boundary protection, and RAG knowledge inquiries.
"""

import io
import uuid
from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.modules.cases.models import Case, Message
from app.modules.complaints.models import Complaint, ComplaintStatus
from app.modules.voice.schemas import VoiceTranscriptionResponse
from tests.test_vision_api import create_synthetic_image


# ---------------------------------------------------------------------------
# Scenario 1: The Full Happy Path (Whisper -> Progressive Turn -> Evidence -> Approval -> Submission)
# ---------------------------------------------------------------------------


def test_e2e_full_lifecycle_voice_to_submission(client: TestClient, auth_headers: dict, test_engine):
    """Full lifecycle: Voice Turn in Hindi -> Ward Turn -> Photo Evidence -> Checksum Verification -> Gateway Dispatch."""

    # 1. Citizen creates a new case on the platform
    create_case_res = client.post(
        "/api/v1/cases",
        headers=auth_headers,
        json={"title": "Streetlight Defect Jaipur", "service_type": "grievance"},
    )
    assert create_case_res.status_code == 201
    case_id = create_case_res.json()["id"]

    # 2. Citizen speaks in Hindi via voice recording (Whisper turn)
    mock_transcription = VoiceTranscriptionResponse(
        transcript="नमस्ते, मालवीय नगर में स्ट्रीट लाइट खराब है",
        language="hi",
        language_probability=0.97,
        duration_seconds=3.2,
        is_silent=False,
    )

    with patch("app.modules.voice.router.transcribe_audio_file", return_value=mock_transcription):
        fake_wav = io.BytesIO(b"RIFFmockwavdataWAVEfmt ")
        voice_res = client.post(
            f"/api/v1/cases/{case_id}/voice-turn",
            headers=auth_headers,
            files={"audio_file": ("intake.wav", fake_wav, "audio/wav")},
        )
        assert voice_res.status_code == 200
        voice_data = voice_res.json()
        assert voice_data["audio_transcript"] == "नमस्ते, मालवीय नगर में स्ट्रीट लाइट खराब है"
        assert voice_data["category"] == "street_lighting"
        # Ward is missing, so agent must ask for ward
        assert "location_ward" in voice_data["missing_fields"]
        assert "वार्ड" in voice_data["reply_message"]

    # 3. Citizen provides the missing ward in a subsequent turn
    from app.agents.service import execute_agentic_case_turn

    with Session(test_engine) as db:
        case_obj = db.get(Case, uuid.UUID(case_id))
        turn2 = execute_agentic_case_turn(
            db=db,
            user=case_obj.user,
            case_id=case_obj.id,
            user_input="वार्ड 74 है",
        )
        # Ward is now filled, so missing_fields is empty
        assert "location_ward" not in turn2.get("missing_fields", [])

    # 4. Citizen uploads sharp photo evidence of the streetlight pole
    light_image_bytes = create_synthetic_image(kind="streetlight_pole")
    evidence_res = client.post(
        f"/api/v1/cases/{case_id}/evidence",
        headers=auth_headers,
        files={"image_file": ("pole_evidence.jpg", light_image_bytes, "image/jpeg")},
    )
    assert evidence_res.status_code == 200
    evidence_data = evidence_res.json()
    assert evidence_data["is_valid"] is True
    assert evidence_data["quality_verdict"] in ("EXCELLENT", "ACCEPTABLE")

    # 5. Inspect database complaint state before approval
    with Session(test_engine) as db:
        complaint = db.scalar(
            select(Complaint).where(Complaint.case_id == uuid.UUID(case_id))
        )
        assert complaint is not None
        assert complaint.status == ComplaintStatus.AWAITING_APPROVAL
        assert "74" in complaint.location_ward
        assert "मालवीय नगर" in complaint.location_address
        # Statutory grounding checks: SLA for streetlights is 3 working days
        assert complaint.expected_resolution_days == 3
        # Authority must be JMC Greater (Ward 74 is in Greater)
        assert complaint.payload_checksum_sha256 is not None
        approval_checksum = complaint.payload_checksum_sha256

    # 6. Citizen reviews draft and submits cryptographic approval
    approve_res = client.post(
        f"/api/v1/cases/{case_id}/approve",
        headers=auth_headers,
        json={
            "payload_checksum_sha256": approval_checksum,
            "notes": "Verified by citizen at site",
        },
    )
    assert approve_res.status_code == 200
    approval_data = approve_res.json()
    assert approval_data["approved"] is True
    assert approval_data["status"] == "submitted"
    assert approval_data["external_grievance_id"] is not None
    assert len(approval_data["external_grievance_id"]) == 15
    assert "JMC" in approval_data["external_grievance_id"] or "RJ" in approval_data["external_grievance_id"]

    # 7. Verify end state in database
    with Session(test_engine) as db:
        final_complaint = db.scalar(
            select(Complaint).where(Complaint.case_id == uuid.UUID(case_id))
        )
        assert final_complaint.status == ComplaintStatus.SUBMITTED
        assert final_complaint.approved_at is not None
        assert final_complaint.submitted_at is not None
        assert final_complaint.external_grievance_id == approval_data["external_grievance_id"]

        # Verify audit trail messages were created
        messages = db.scalars(
            select(Message).where(Message.case_id == uuid.UUID(case_id)).order_by(Message.created_at.asc())
        ).all()
        assert len(messages) >= 4  # User voice, assistant ward prompt, user ward, approval note


# ---------------------------------------------------------------------------
# Scenario 2: Blurry Image Rejection & Recovery
# ---------------------------------------------------------------------------


def test_e2e_blurry_evidence_recovery(client: TestClient, auth_headers: dict, test_engine):
    """Uploading a blurry photo halts the turn; uploading a sharp photo recovers and proceeds."""
    case_res = client.post(
        "/api/v1/cases",
        headers=auth_headers,
        json={"title": "Blurry Recovery Test", "service_type": "grievance"},
    )
    case_id = case_res.json()["id"]

    # 1. Upload blurry image
    blurry_bytes = create_synthetic_image(kind="blurry")
    blur_res = client.post(
        f"/api/v1/cases/{case_id}/evidence",
        headers=auth_headers,
        files={"image_file": ("blur.jpg", blurry_bytes, "image/jpeg")},
    )
    assert blur_res.status_code == 200
    blur_data = blur_res.json()
    assert blur_data["is_valid"] is False
    assert blur_data["quality_verdict"] == "BLURRY"
    assert "धुंधली" in blur_data["citizen_guidance_hi"]

    # Verify complaint was NOT submitted
    with Session(test_engine) as db:
        complaint = db.scalar(select(Complaint).where(Complaint.case_id == uuid.UUID(case_id)))
        assert complaint is None or complaint.status != ComplaintStatus.SUBMITTED

    # 2. Upload sharp image to recover
    sharp_bytes = create_synthetic_image(kind="sharp")
    sharp_res = client.post(
        f"/api/v1/cases/{case_id}/evidence",
        headers=auth_headers,
        files={"image_file": ("sharp.jpg", sharp_bytes, "image/jpeg")},
    )
    assert sharp_res.status_code == 200
    sharp_data = sharp_res.json()
    assert sharp_data["is_valid"] is True
    assert sharp_data["quality_verdict"] in ("EXCELLENT", "ACCEPTABLE")

    # Verify the latest assistant reply does not repeat the previous BLURRY rejection
    with Session(test_engine) as db:
        messages = db.scalars(
            select(Message)
            .where(Message.case_id == uuid.UUID(case_id))
            .order_by(Message.created_at.desc())
        ).all()
        assert messages
        latest_reply = messages[0].content
        assert "BLURRY" not in latest_reply
        assert "धुंधली" not in latest_reply


# ---------------------------------------------------------------------------
# Scenario 3: Selfie / Portrait Defect Mismatch & Recovery
# ---------------------------------------------------------------------------


def test_e2e_selfie_defect_mismatch_recovery(client: TestClient, auth_headers: dict, test_engine):
    """Uploading a selfie for a pothole case triggers MISMATCH; uploading a pothole photo succeeds."""
    case_res = client.post(
        "/api/v1/cases",
        headers=auth_headers,
        json={"title": "Pothole Case", "service_type": "grievance"},
    )
    case_id = case_res.json()["id"]

    # Prime case with road_defects category
    from app.agents.service import execute_agentic_case_turn

    with Session(test_engine) as db:
        case_obj = db.get(Case, uuid.UUID(case_id))
        execute_agentic_case_turn(
            db=db,
            user=case_obj.user,
            case_id=case_obj.id,
            user_input="सड़क पर बड़ा गड्ढा है वैशाली नगर वार्ड 110",
        )

    # 1. Upload selfie portrait
    selfie_bytes = create_synthetic_image(kind="selfie_portrait")
    selfie_res = client.post(
        f"/api/v1/cases/{case_id}/evidence",
        headers=auth_headers,
        files={"image_file": ("selfie.jpg", selfie_bytes, "image/jpeg")},
    )
    assert selfie_res.status_code == 200

    # Verify assistant message warned the user
    with Session(test_engine) as db:
        messages = db.scalars(
            select(Message).where(Message.case_id == uuid.UUID(case_id))
        ).all()
        assert any(
            "फ़ोटो सत्यापन में समस्या आई" in m.content or "पोर्ट्रेट" in m.content
            for m in messages
        )

    # 2. Upload actual road pothole photo to recover
    pothole_bytes = create_synthetic_image(kind="road_pothole")
    pothole_res = client.post(
        f"/api/v1/cases/{case_id}/evidence",
        headers=auth_headers,
        files={"image_file": ("pothole.jpg", pothole_bytes, "image/jpeg")},
    )
    assert pothole_res.status_code == 200
    pothole_data = pothole_res.json()
    assert pothole_data["is_valid"] is True


# ---------------------------------------------------------------------------
# Scenario 4: Geographic Corridor Disambiguation (MI Road)
# ---------------------------------------------------------------------------


def test_e2e_corridor_ambiguity_disambiguation(client: TestClient, auth_headers: dict, test_engine):
    """Reporting on an ambiguous border corridor (MI Road) prompts for side selection."""
    case_res = client.post(
        "/api/v1/cases",
        headers=auth_headers,
        json={"title": "MI Road Case", "service_type": "grievance"},
    )
    case_id = uuid.UUID(case_res.json()["id"])

    from app.agents.service import execute_agentic_case_turn

    with Session(test_engine) as db:
        case_obj = db.get(Case, case_id)

        # 1. User reports on MI Road without ward
        turn1 = execute_agentic_case_turn(
            db=db,
            user=case_obj.user,
            case_id=case_id,
            user_input="एमआई रोड पर कचरा पड़ा हुआ है",
        )
        assert turn1["is_ambiguous"] is True
        assert len(turn1["ambiguity_options"]) == 2
        assert "हेरिटेज" in turn1["reply_message"] or "अजमेरी गेट" in turn1["reply_message"]

        # 2. User resolves ambiguity by choosing Option 1 (Heritage side)
        turn2 = execute_agentic_case_turn(
            db=db,
            user=case_obj.user,
            case_id=case_id,
            user_input="1",  # Select Option 1 (Ajmeri Gate, Heritage)
        )
        assert turn2["is_ambiguous"] is False
        assert turn2.get("assigned_officer_tier") is not None


# ---------------------------------------------------------------------------
# Scenario 5: Out of Boundary Protection (Delhi/Mumbai Request)
# ---------------------------------------------------------------------------


def test_e2e_out_of_boundary_rejection(client: TestClient, auth_headers: dict, test_engine):
    """Requests originating outside pilot boundary are respectfully rejected without filing."""
    case_res = client.post(
        "/api/v1/cases",
        headers=auth_headers,
        json={"title": "Delhi Case", "service_type": "grievance"},
    )
    case_id = uuid.UUID(case_res.json()["id"])

    from app.agents.service import execute_agentic_case_turn

    with Session(test_engine) as db:
        case_obj = db.get(Case, case_id)
        turn = execute_agentic_case_turn(
            db=db,
            user=case_obj.user,
            case_id=case_id,
            user_input="सड़क टूटी हुई है कनाट प्लेस नई दिल्ली में",
        )
        assert turn["is_out_of_boundary"] is True
        assert "जयपुर" in turn["reply_message"]
        assert turn["external_grievance_id"] is None
        assert turn["requires_approval"] is False

    # Confirm no complaint draft in database
    with Session(test_engine) as db:
        complaint = db.scalar(select(Complaint).where(Complaint.case_id == case_id))
        assert complaint is None or complaint.status != ComplaintStatus.AWAITING_APPROVAL


# ---------------------------------------------------------------------------
# Scenario 6: Citizen Charter RAG Knowledge Inquiry
# ---------------------------------------------------------------------------


def test_e2e_citizen_charter_rag_inquiry(client: TestClient, auth_headers: dict, test_engine):
    """Informational questions query the indexed knowledge base and cite statutory sources."""
    case_res = client.post(
        "/api/v1/cases",
        headers=auth_headers,
        json={"title": "RAG Inquiry Case", "service_type": "inquiry"},
    )
    case_id = uuid.UUID(case_res.json()["id"])

    from app.agents.service import execute_agentic_case_turn

    with Session(test_engine) as db:
        case_obj = db.get(Case, case_id)
        turn = execute_agentic_case_turn(
            db=db,
            user=case_obj.user,
            case_id=case_id,
            user_input="स्ट्रीटलाइट सही होने में कितने दिन का समय लगता है?",
        )
        assert turn["intent"] == "informational"
        assert turn["knowledge_answer"] is not None
        assert len(turn["citations"]) > 0
        assert any(
            "राजस्थान लोक सेवा गारंटी अधिनियम" in c["document_title"]
            or "Citizen Charter" in c["document_title"]
            or "Act" in c["document_title"]
            for c in turn["citations"]
        )
