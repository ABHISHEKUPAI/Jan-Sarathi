"""Schemas for voice transcription and audio processing."""

from pydantic import BaseModel, Field


class VoiceTranscriptionResponse(BaseModel):
    """Transcription output returned to the client."""

    transcript: str = Field(..., description="Transcribed natural language text")
    language: str = Field(default="hi", description="Detected language code (e.g. 'hi', 'en')")
    language_probability: float = Field(
        default=1.0, description="Model confidence in language detection"
    )
    duration_seconds: float = Field(
        default=0.0, description="Duration of processed audio in seconds"
    )
    is_silent: bool = Field(
        default=False, description="True if no audible speech was detected"
    )


class VoiceTurnResponse(BaseModel):
    """Combined voice-to-agent turn response."""

    audio_transcript: str = Field(..., description="Spoken input transcribed by Whisper")
    detected_language: str = Field(..., description="Detected language code")
    reply_message: str = Field(..., description="Assistant conversational response")
    next_step: str | None = Field(None, description="Next pipeline action hint (e.g. 'wait_for_proof')")
    intent: str | None = Field(None, description="Classified intent")
    category: str | None = Field(None, description="Classified grievance category")
    missing_fields: list[str] = Field(
        default_factory=list, description="Fields still needed from citizen"
    )
    requires_approval: bool = Field(
        default=False, description="True if formal complaint draft is ready for review"
    )
    draft_description: str | None = Field(
        None, description="Formatted draft description if formulated"
    )
    approval_hash: str | None = Field(
        None, description="SHA-256 payload checksum for citizen consent"
    )
    speech_lang_tag: str = Field(
        default="hi-IN",
        description="BCP-47 TTS locale tag for voice synthesis (e.g. 'hi-IN', 'en-IN')",
    )
    expected_days: int | None = None
    assigned_officer_tier: str | None = None
    structured_fields: list[dict[str, str]] = Field(default_factory=list)


class SpeechRequest(BaseModel):
    """Text-to-speech synthesis request payload."""

    text: str = Field(..., min_length=1, max_length=3000)
    language: str | None = Field(
        default=None,
        description="Optional language code ('hi', 'hi-IN', 'en', 'en-IN'). Auto-detected if omitted.",
    )
    concise: bool = Field(
        default=True,
        description="Condense long drafts/lists into a brisk 1-2 sentence spoken summary for low latency.",
    )
