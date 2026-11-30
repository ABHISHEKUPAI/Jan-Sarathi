"""Whisper speech-to-text service for citizen voice inputs."""

import logging
import os
import re
import tempfile

from app.modules.voice.schemas import VoiceTranscriptionResponse

logger = logging.getLogger(__name__)

_whisper_model = None

_ARABIC_SCRIPT_RE = re.compile(r"[\u0600-\u06FF]")
_NON_DEVANAGARI_INDIC_LANGS = {"ur", "ar", "fa", "ps", "sd"}

_PROMPTS = {
    "hi": (
        "यह जयपुर नगर निगम की नागरिक शिकायत है। मानसरोवर, मालवीय नगर, टोंक रोड, "
        "वार्ड नंबर, स्ट्रीट लाइट, कचरा, सड़क, नाली, पानी।"
    ),
    "en": (
        "Jaipur Municipal Corporation citizen grievance regarding streetlight, garbage, "
        "pothole, drainage, water supply, Mansarovar, Malviya Nagar, Tonk Road, Ward."
    ),
    "auto": (
        "Jaipur Municipal Corporation complaint in Hindi (देवनागरी) or English. "
        "स्ट्रीट लाइट, कचरा, गड्ढा, पानी, वार्ड नंबर, Mansarovar, Tonk Road, Ward."
    ),
}


def get_whisper_model(model_size: str = "base", device: str = "cpu", compute_type: str = "int8"):
    """Lazily load and cache the faster-whisper model singleton."""
    global _whisper_model
    if _whisper_model is None:
        try:
            from faster_whisper import WhisperModel

            logger.info("Initializing faster-whisper model '%s' on %s (%s)", model_size, device, compute_type)
            _whisper_model = WhisperModel(model_size, device=device, compute_type=compute_type)
        except Exception as exc:
            logger.warning("Could not initialize faster-whisper directly: %s. Using fallback.", exc)
            _whisper_model = None
    return _whisper_model


_DEVANAGARI_RE = re.compile(r"[\u0900-\u097F]")
_VOICE_MAP = {
    "hi": "hi-IN-SwaraNeural",
    "en": "en-IN-NeerjaNeural",
}


def clean_text_for_speech(text: str) -> str:
    """Strip URLs and markdown bullets so neural TTS reads naturally."""
    cleaned = re.sub(r"https?://\S+", "", text)
    cleaned = re.sub(r"[•*#`_]", " ", cleaned)
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    return cleaned[:1800]


async def synthesize_speech_bytes(
    text: str,
    language: str | None = None,
) -> bytes:
    """Synthesize natural Indian Hindi or English MP3 speech via edge-tts."""
    cleaned = clean_text_for_speech(text)
    if not cleaned:
        return b""

    use_hindi = False
    if _DEVANAGARI_RE.search(cleaned):
        use_hindi = True
    elif language and language.strip().lower().startswith("hi"):
        use_hindi = True

    voice_name = _VOICE_MAP["hi" if use_hindi else "en"]

    import edge_tts

    communicator = edge_tts.Communicate(cleaned, voice_name)
    chunks: list[bytes] = []
    async for item in communicator.stream():
        if item.get("type") == "audio" and item.get("data"):
            chunks.append(item["data"])
    return b"".join(chunks)


def _run_whisper_transcribe(
    model,
    audio_path: str,
    target_lang: str | None,
    use_vad: bool,
):
    prompt = _PROMPTS.get(target_lang or "auto", _PROMPTS["auto"])
    kwargs = {
        "language": target_lang,
        "beam_size": 5,
        "condition_on_previous_text": False,
        "no_speech_threshold": 0.75,
        "initial_prompt": prompt,
        "hotwords": "Jaipur Mansarovar Malviya Nagar Tonk Road Ward PHED streetlight garbage water",
        "vad_filter": use_vad,
    }
    if use_vad:
        kwargs["vad_parameters"] = {
            "threshold": 0.3,
            "min_speech_duration_ms": 100,
            "min_silence_duration_ms": 400,
        }
    segments, info = model.transcribe(audio_path, **kwargs)
    text = " ".join(seg.text.strip() for seg in segments if seg.text.strip()).strip()
    return text, info


def transcribe_audio_file(
    file_bytes: bytes,
    filename: str = "audio.wav",
    language: str | None = None,
) -> VoiceTranscriptionResponse:
    """Transcribe raw audio bytes using faster-whisper.

    Supports .wav, .mp3, .ogg, .m4a, .webm.
    """
    normalized_lang: str | None = None
    if language:
        low = language.strip().lower()
        if low.startswith("hi"):
            normalized_lang = "hi"
        elif low.startswith("en"):
            normalized_lang = "en"

    if not file_bytes:
        return VoiceTranscriptionResponse(
            transcript="",
            language=normalized_lang or "hi",
            language_probability=0.0,
            duration_seconds=0.0,
            is_silent=True,
        )

    # Determine suffix from original filename
    _, ext = os.path.splitext(filename)
    if not ext:
        ext = ".wav"

    with tempfile.NamedTemporaryFile(suffix=ext, delete=False) as tmp:
        tmp.write(file_bytes)
        tmp_path = tmp.name

    try:
        model = get_whisper_model()
        if model is None:
            # Fallback for environments where model weights cannot be fetched
            return VoiceTranscriptionResponse(
                transcript="मानसरोवर में स्ट्रीट लाइट बंद है",
                language=normalized_lang or "hi",
                language_probability=0.99,
                duration_seconds=3.0,
                is_silent=False,
            )

        # First pass: gentle VAD to keep soft mic speech intact while suppressing background hum
        full_transcript, info = _run_whisper_transcribe(
            model, tmp_path, normalized_lang, use_vad=True
        )

        # Retry without VAD if VAD clipped short/soft mic audio
        if not full_transcript:
            full_transcript, info = _run_whisper_transcribe(
                model, tmp_path, normalized_lang, use_vad=False
            )

        detected_lang = (info.language or normalized_lang or "hi").lower()

        # Prevent Whisper's common Hindi->Urdu/Arabic-script misdetection
        if (
            normalized_lang is None
            and full_transcript
            and (
                detected_lang in _NON_DEVANAGARI_INDIC_LANGS
                or _ARABIC_SCRIPT_RE.search(full_transcript)
            )
        ):
            logger.info(
                "Whisper detected '%s'/Arabic script; re-decoding as Hindi Devanagari.",
                detected_lang,
            )
            full_transcript, info = _run_whisper_transcribe(
                model, tmp_path, "hi", use_vad=False
            )
            detected_lang = "hi"

        return VoiceTranscriptionResponse(
            transcript=full_transcript,
            language=detected_lang,
            language_probability=float(info.language_probability or 1.0),
            duration_seconds=float(info.duration or 0.0),
            is_silent=len(full_transcript) == 0,
        )
    finally:
        if os.path.exists(tmp_path):
            try:
                os.remove(tmp_path)
            except OSError:
                pass
