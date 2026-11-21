"""Tests for Voice Transcription and Audio Turn APIs."""

import io
from unittest.mock import patch
import pytest
from app.modules.voice.schemas import VoiceTranscriptionResponse


def test_voice_transcribe_empty_file(client):
    """Uploading an empty file should return 400 Bad Request."""
    response = client.post(
        "/api/v1/voice/transcribe",
        files={"audio_file": ("test.wav", b"", "audio/wav")},
    )
    assert response.status_code == 400
    assert "empty" in response.json()["detail"].lower()


def test_voice_transcribe_with_whisper(client):
    """Uploading an audio file returns transcription response."""
    # Mock transcribe_audio_file to decouple network weights download in test environment
    mock_transcription = VoiceTranscriptionResponse(
        transcript="मानसरोवर में स्ट्रीट लाइट बंद है",
        language="hi",
        language_probability=0.98,
        duration_seconds=3.5,
        is_silent=False,
    )

    with patch("app.modules.voice.router.transcribe_audio_file", return_value=mock_transcription):
        fake_wav = io.BytesIO(b"RIFFdummydataWAVEfmt ")
        response = client.post(
            "/api/v1/voice/transcribe",
            files={"audio_file": ("sample.wav", fake_wav, "audio/wav")},
        )
        assert response.status_code == 200
        data = response.json()
        assert data["transcript"] == "मानसरोवर में स्ट्रीट लाइट बंद है"
        assert data["language"] == "hi"
        assert data["duration_seconds"] == 3.5
        assert data["is_silent"] is False


def test_voice_turn_requires_auth(client):
    """Voice turn without JWT token returns 401 Unauthorized."""
    fake_wav = io.BytesIO(b"RIFFdummydataWAVEfmt ")
    response = client.post(
        "/api/v1/cases/00000000-0000-0000-0000-000000000000/voice-turn",
        files={"audio_file": ("sample.wav", fake_wav, "audio/wav")},
    )
    assert response.status_code == 401


def test_voice_turn_authenticated_case_flow(client, auth_headers):
    """Authenticated voice turn runs Whisper and triggers LangGraph agent loop."""
    # 1. Create a case
    case_res = client.post(
        "/api/v1/cases",
        headers=auth_headers,
        json={"title": "Voice Case Test", "service_type": "grievance"},
    )
    assert case_res.status_code == 201
    case_id = case_res.json()["id"]

    mock_transcription = VoiceTranscriptionResponse(
        transcript="मानसरोवर में स्ट्रीट लाइट बंद है",
        language="hi",
        language_probability=0.98,
        duration_seconds=3.2,
        is_silent=False,
    )

    with patch("app.modules.voice.router.transcribe_audio_file", return_value=mock_transcription):
        fake_wav = io.BytesIO(b"RIFFdummydataWAVEfmt ")
        turn_res = client.post(
            f"/api/v1/cases/{case_id}/voice-turn",
            headers=auth_headers,
            files={"audio_file": ("sample.wav", fake_wav, "audio/wav")},
        )
        assert turn_res.status_code == 200
        data = turn_res.json()
        assert data["audio_transcript"] == "मानसरोवर में स्ट्रीट लाइट बंद है"
        assert data["category"] == "street_lighting"
        assert "location_ward" in data["missing_fields"]
        assert len(data["reply_message"]) > 0
