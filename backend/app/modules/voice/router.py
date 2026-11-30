"""API router for voice transcription and agentic audio interactions."""

from uuid import UUID

from fastapi import APIRouter, Depends, File, HTTPException, Query, Response, UploadFile, status
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session

from app.agents.service import execute_agentic_case_turn
from app.core.rate_limiter import heavy_media_limiter
from app.db.session import get_db
from app.modules.auth.dependencies import get_current_user
from app.modules.auth.models import User
from app.modules.voice.schemas import (
    SpeechRequest,
    VoiceTranscriptionResponse,
    VoiceTurnResponse,
)
from app.modules.voice.service import (
    stream_speech_chunks,
    synthesize_speech_bytes,
    transcribe_audio_file,
)

router = APIRouter(tags=["Voice & Audio Processing"])


@router.post(
    "/voice/transcribe",
    response_model=VoiceTranscriptionResponse,
    summary="Transcribe uploaded speech audio file using Whisper",
    dependencies=[Depends(heavy_media_limiter)],
)
async def transcribe_audio_endpoint(
    audio_file: UploadFile = File(..., description="Audio file in WAV, MP3, OGG, or WebM format"),
    language: str | None = Query(None, description="Optional target language hint (e.g. 'hi', 'en')"),
) -> VoiceTranscriptionResponse:
    """Accept an audio recording from the citizen, run faster-whisper, and return text transcription."""
    contents = await audio_file.read()
    if not contents:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Uploaded audio file is empty",
        )

    filename = audio_file.filename or "recording.wav"
    result = transcribe_audio_file(file_bytes=contents, filename=filename, language=language)
    return result


@router.post(
    "/cases/{case_id}/voice-turn",
    response_model=VoiceTurnResponse,
    summary="Process spoken audio turn inside a case using Whisper and LangGraph",
    dependencies=[Depends(heavy_media_limiter)],
)
async def voice_turn_endpoint(
    case_id: UUID,
    audio_file: UploadFile = File(..., description="Audio recording of citizen grievance"),
    language: str | None = Query(
        None,
        description="Optional language hint ('hi' for Hindi Devanagari; omit or 'auto' for bilingual EN/HI)",
    ),
    offer_proof: bool = Query(
        False,
        description="Offer optional photo proof prompt before drafting complaint",
    ),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> VoiceTurnResponse:
    """End-to-end voice processing:

    1. Citizen speaks into mic.
    2. Whisper transcribes audio to natural language text.
    3. LangGraph agentic state machine executes multi-agent coordination.
    4. Returns transcript and agent action response.
    """
    contents = await audio_file.read()
    if not contents:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Uploaded audio file is empty",
        )

    filename = audio_file.filename or "speech.wav"
    transcription = transcribe_audio_file(
        file_bytes=contents,
        filename=filename,
        language=language,
    )

    if transcription.is_silent or not transcription.transcript.strip():
        return VoiceTurnResponse(
            audio_transcript="",
            detected_language=transcription.language,
            reply_message="कोई आवाज़ सुनाई नहीं दी। कृपया माइक्रोफ़ोन के पास आकर दोबारा बोलें।",
            intent=None,
            category=None,
            missing_fields=[],
            requires_approval=False,
            draft_description=None,
            approval_hash=None,
            speech_lang_tag="hi-IN",
        )

    # Dispatch to LangGraph multi-agent pipeline
    agent_result = execute_agentic_case_turn(
        db=db,
        user=current_user,
        case_id=case_id,
        user_input=transcription.transcript,
        citizen_approved=False,
        offer_proof=offer_proof,
    )

    lang_code = transcription.language or "hi"
    speech_tag = "hi-IN" if str(lang_code).lower().startswith("hi") else "en-IN"

    return VoiceTurnResponse(
        audio_transcript=transcription.transcript,
        detected_language=transcription.language,
        reply_message=agent_result["reply_message"],
        next_step=agent_result.get("next_step"),
        intent=agent_result.get("intent"),
        category=agent_result.get("category"),
        missing_fields=agent_result.get("missing_fields", []),
        requires_approval=agent_result.get("requires_approval", False),
        draft_description=agent_result.get("draft_description"),
        approval_hash=agent_result.get("approval_hash"),
        speech_lang_tag=speech_tag,
        expected_days=agent_result.get("expected_days"),
        assigned_officer_tier=agent_result.get("assigned_officer_tier"),
        structured_fields=agent_result.get("structured_fields", []),
    )


@router.post(
    "/voice/speak",
    summary="Synthesize natural Hindi or English speech audio (MP3) for assistant replies",
    dependencies=[Depends(heavy_media_limiter)],
)
async def synthesize_speech_endpoint(
    payload: SpeechRequest,
) -> Response:
    """Convert assistant text into natural Indian English or Hindi MP3 audio."""
    try:
        audio_bytes = await synthesize_speech_bytes(
            text=payload.text,
            language=payload.language,
            concise=payload.concise,
        )
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=f"Text-to-speech synthesis unavailable: {exc}",
        ) from exc

    if not audio_bytes:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No speakable text provided",
        )

    return Response(
        content=audio_bytes,
        media_type="audio/mpeg",
        headers={"Cache-Control": "no-store"},
    )


@router.get(
    "/voice/stream",
    summary="Stream low-latency Hindi or English MP3 speech chunks directly to browser <audio>",
    dependencies=[Depends(heavy_media_limiter)],
)
async def stream_speech_endpoint(
    text: str = Query(..., min_length=1, max_length=3000),
    language: str | None = Query(default=None),
    concise: bool = Query(default=True),
) -> StreamingResponse:
    """Stream MP3 audio frames as edge-tts produces them to minimize time-to-first-audio."""
    if not text.strip():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No speakable text provided",
        )

    return StreamingResponse(
        stream_speech_chunks(text=text, language=language, concise=concise),
        media_type="audio/mpeg",
        headers={"Cache-Control": "no-store"},
    )
