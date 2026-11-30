"""Tests for Voice Transcription and Audio Turn APIs."""

import io
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

from app.modules.voice.schemas import VoiceTranscriptionResponse
from app.modules.voice.service import transcribe_audio_file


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


def test_transcribe_redecodes_urdu_arabic_script_to_hindi_devanagari():
    """Whisper misdetection as Urdu/Arabic script must re-decode into Hindi Devanagari."""
    calls = []

    def fake_transcribe(audio_path, **kwargs):
        calls.append(kwargs)
        if kwargs.get("language") is None:
            return (
                [SimpleNamespace(text="مانسروور میں سٹریٹ لائٹ خراب ہے")],
                SimpleNamespace(language="ur", language_probability=0.81, duration=2.4),
            )
        return (
            [SimpleNamespace(text="मानसरोवर में स्ट्रीट लाइट खराब है")],
            SimpleNamespace(language="hi", language_probability=0.95, duration=2.4),
        )

    fake_model = MagicMock()
    fake_model.transcribe.side_effect = fake_transcribe

    with (
        patch("app.modules.voice.service.settings.groq_api_key", None),
        patch("app.modules.voice.service.get_whisper_model", return_value=fake_model),
    ):
        res = transcribe_audio_file(b"RIFFdummyWAVE", filename="mic.webm", language=None)

    assert len(calls) == 2
    assert calls[0]["language"] is None
    assert calls[1]["language"] == "hi"
    assert res.language == "hi"
    assert "मानसरोवर" in res.transcript


def test_transcribe_retries_without_vad_when_first_pass_empty():
    """Soft or brief mic clips filtered by VAD should retry with vad_filter=False."""
    vad_flags = []

    def fake_transcribe(audio_path, **kwargs):
        vad_flags.append(kwargs.get("vad_filter"))
        if kwargs.get("vad_filter"):
            return [], SimpleNamespace(language="en", language_probability=0.7, duration=1.2)
        return (
            [SimpleNamespace(text="Streetlight broken in Ward 24")],
            SimpleNamespace(language="en", language_probability=0.92, duration=1.2),
        )

    fake_model = MagicMock()
    fake_model.transcribe.side_effect = fake_transcribe

    with (
        patch("app.modules.voice.service.settings.groq_api_key", None),
        patch("app.modules.voice.service.get_whisper_model", return_value=fake_model),
    ):
        res = transcribe_audio_file(b"RIFFdummyWAVE", filename="mic.webm", language=None)

    assert vad_flags == [True, False]
    assert res.is_silent is False
    assert res.transcript == "Streetlight broken in Ward 24"


def test_transcribe_uses_groq_whisper_and_guards_urdu_script():
    """When GROQ_API_KEY is configured, use Groq Whisper large-v3-turbo and guard Urdu script."""
    calls = []

    def fake_post(url, headers=None, data=None, files=None, timeout=None):
        calls.append({"url": url, "data": dict(data or {})})
        resp = MagicMock()
        resp.raise_for_status.return_value = None
        if "language" not in (data or {}):
            resp.json.return_value = {
                "text": "مانسروور میں سٹریٹ لائٹ خراب ہے",
                "language": "urdu",
                "duration": 2.1,
            }
        else:
            resp.json.return_value = {
                "text": "मानसरोवर में स्ट्रीट लाइट खराब है",
                "language": "hindi",
                "duration": 2.1,
            }
        return resp

    with (
        patch("app.modules.voice.service.settings.groq_api_key", "gsk_test_dummy_key"),
        patch("httpx.post", side_effect=fake_post),
    ):
        res = transcribe_audio_file(b"RIFFdummyWAVE", filename="mic.webm", language=None)

    assert len(calls) == 2
    assert calls[0]["data"]["model"] == "whisper-large-v3-turbo"
    assert calls[1]["data"]["language"] == "hi"
    assert res.language == "hi"
    assert "मानसरोवर" in res.transcript


def test_transcribe_falls_back_to_local_whisper_when_groq_errors():
    """If Groq API fails, transcribe_audio_file falls back cleanly to local faster-whisper."""
    fake_model = MagicMock()
    fake_model.transcribe.return_value = (
        [SimpleNamespace(text="Fallback local transcript")],
        SimpleNamespace(language="en", language_probability=0.95, duration=1.5),
    )

    with (
        patch("app.modules.voice.service.settings.groq_api_key", "gsk_test_dummy_key"),
        patch("httpx.post", side_effect=RuntimeError("Groq temporary outage")),
        patch("app.modules.voice.service.get_whisper_model", return_value=fake_model),
    ):
        res = transcribe_audio_file(b"RIFFdummyWAVE", filename="mic.webm", language="en")

    assert res.transcript == "Fallback local transcript"
    assert res.language == "en"


def test_voice_speak_endpoint_returns_mp3_audio(client):
    """POST /api/v1/voice/speak returns MP3 audio bytes from neural TTS."""
    from unittest.mock import AsyncMock

    with patch(
        "app.modules.voice.router.synthesize_speech_bytes",
        new=AsyncMock(return_value=b"ID3dummyMP3audioBytes"),
    ) as mock_tts:
        res = client.post(
            "/api/v1/voice/speak",
            json={
                "text": "आपकी शिकायत दर्ज हो गई है।",
                "language": "hi-IN",
            },
        )
    assert res.status_code == 200
    assert res.headers["content-type"].startswith("audio/mpeg")
    assert res.content == b"ID3dummyMP3audioBytes"
    mock_tts.assert_awaited_once()


def test_summarize_text_for_speech_condenses_long_legal_drafts():
    """Long structured Section-4 drafts should condense into crisp 1-2 sentence summaries."""
    from app.modules.voice.service import summarize_text_for_speech

    hindi_draft = (
        "आपकी शिकायत का वैधानिक प्रारूप तैयार है। कृपया विवरण जांचें:\n"
        "• विभाग: जयपुर नगर निगम\n"
        "• श्रेणी: streetlight\n"
        "Draft Statement: मानसरोवर सेक्टर 3 में पिछले चार दिनों से स्ट्रीट लाइट बंद है "
        + ("अतिरिक्त विवरण " * 30)
    )
    hindi_spoken = summarize_text_for_speech(hindi_draft, concise=True)
    assert len(hindi_spoken) < 120
    assert "प्रारूप तैयार है" in hindi_spoken

    english_draft = (
        "Your formal complaint draft is ready for review:\n"
        "• Authority: JMC Greater\n"
        "Draft Statement: Streetlight pole 12 in Ward 24 has been non-functional for 5 days. "
        + ("Extra legal details for portal filing. " * 20)
    )
    english_spoken = summarize_text_for_speech(english_draft, concise=True)
    assert len(english_spoken) < 120
    assert "draft is ready" in english_spoken.lower()

    short_question = "Which ward number or landmark is affected?"
    assert summarize_text_for_speech(short_question, concise=True) == short_question


def test_voice_stream_endpoint_streams_mp3_and_hits_cache(client):
    """GET /api/v1/voice/stream yields MP3 chunks immediately and reuses the LRU cache."""
    from app.modules.voice import service as voice_service

    voice_service._TTS_CACHE.clear()
    fake_chunks = [
        {"type": "audio", "data": b"ID3chunk1"},
        {"type": "audio", "data": b"chunk2MP3"},
    ]

    class _FakeCommunicator:
        def __init__(self, text, voice, rate=None):
            self.text = text
            self.voice = voice
            self.rate = rate

        async def stream(self):
            for item in fake_chunks:
                yield item

    with patch("edge_tts.Communicate", side_effect=_FakeCommunicator) as mock_comm:
        first = client.get(
            "/api/v1/voice/stream",
            params={"text": "मानसरोवर में कौन सा वार्ड है?", "language": "hi-IN"},
        )
        assert first.status_code == 200
        assert first.headers["content-type"].startswith("audio/mpeg")
        assert first.content == b"ID3chunk1chunk2MP3"
        assert mock_comm.call_count == 1
        assert mock_comm.call_args.args[1] == "hi-IN-SwaraNeural"

        # Second identical request must be served from the in-memory TTS cache without calling edge_tts
        second = client.get(
            "/api/v1/voice/stream",
            params={"text": "मानसरोवर में कौन सा वार्ड है?", "language": "hi-IN"},
        )
        assert second.status_code == 200
        assert second.content == b"ID3chunk1chunk2MP3"
        assert mock_comm.call_count == 1
