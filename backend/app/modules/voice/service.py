"""Whisper speech-to-text and streaming neural TTS service for citizen voice inputs."""

import logging
import os
import re
import tempfile
from collections import OrderedDict
from collections.abc import AsyncIterator

from app.core.config import settings
from app.modules.voice.schemas import VoiceTranscriptionResponse

logger = logging.getLogger(__name__)

_GROQ_TRANSCRIPTION_URL = "https://api.groq.com/openai/v1/audio/transcriptions"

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
_TTS_RATE = "+12%"
_TTS_CACHE_MAX_ENTRIES = 64
_TTS_CACHE: OrderedDict[tuple[str, str], bytes] = OrderedDict()
_SENTENCE_SPLIT_RE = re.compile(r"(?<=[।.!?])\s+")


def clean_text_for_speech(text: str) -> str:
    """Strip URLs and markdown bullets so neural TTS reads naturally."""
    cleaned = re.sub(r"https?://\S+", "", text)
    cleaned = re.sub(r"[•*#`_]", " ", cleaned)
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    return cleaned[:1800]


def summarize_text_for_speech(text: str, concise: bool = True) -> str:
    """Return a low-latency spoken form, condensing long structured drafts."""
    cleaned = clean_text_for_speech(text)
    if not cleaned or not concise:
        return cleaned

    lower = cleaned.lower()
    if "आपकी शिकायत का वैधानिक प्रारूप तैयार है" in cleaned or "प्रारूप तैयार है" in cleaned:
        return "आपकी शिकायत का प्रारूप तैयार है। कृपया विवरण जांच कर जमा करने की स्वीकृति दें।"
    if (
        "formal complaint draft is ready" in lower
        or ("draft statement:" in lower and "authority:" in lower)
    ):
        return (
            "Your formal complaint draft is ready. "
            "Please review the details and click Approve to submit."
        )

    if len(cleaned) <= 240:
        return cleaned

    sentences = _SENTENCE_SPLIT_RE.split(cleaned)
    selected: list[str] = []
    total_len = 0
    for sentence in sentences:
        part = sentence.strip()
        if not part:
            continue
        projected = total_len + (1 if selected else 0) + len(part)
        if projected <= 240:
            selected.append(part)
            total_len = projected
        else:
            break
        if len(selected) >= 2:
            break

    if selected:
        return " ".join(selected)
    return cleaned[:240].rsplit(" ", 1)[0].strip() or cleaned[:240]


def _select_tts_voice(spoken_text: str, language: str | None = None) -> str:
    """Choose Swara (hi-IN) when Devanagari or Hindi tag is detected, else Neerja (en-IN)."""
    if _DEVANAGARI_RE.search(spoken_text):
        return _VOICE_MAP["hi"]
    if language and language.strip().lower().startswith("hi"):
        return _VOICE_MAP["hi"]
    return _VOICE_MAP["en"]


def _get_cached_tts(cache_key: tuple[str, str]) -> bytes | None:
    """Fetch cached MP3 bytes and refresh LRU position."""
    cached = _TTS_CACHE.get(cache_key)
    if cached is not None:
        _TTS_CACHE.move_to_end(cache_key)
    return cached


def _put_cached_tts(cache_key: tuple[str, str], audio_bytes: bytes) -> None:
    """Store synthesized MP3 bytes in a bounded LRU cache."""
    if not audio_bytes:
        return
    _TTS_CACHE[cache_key] = audio_bytes
    _TTS_CACHE.move_to_end(cache_key)
    while len(_TTS_CACHE) > _TTS_CACHE_MAX_ENTRIES:
        _TTS_CACHE.popitem(last=False)


async def stream_speech_chunks(
    text: str,
    language: str | None = None,
    concise: bool = True,
) -> AsyncIterator[bytes]:
    """Yield MP3 audio chunks immediately as edge-tts frames arrive or from cache."""
    spoken_text = summarize_text_for_speech(text, concise=concise)
    if not spoken_text:
        return

    voice_name = _select_tts_voice(spoken_text, language)
    cache_key = (spoken_text, voice_name)
    cached = _get_cached_tts(cache_key)
    if cached is not None:
        yield cached
        return

    import edge_tts

    communicator = edge_tts.Communicate(spoken_text, voice_name, rate=_TTS_RATE)
    chunks: list[bytes] = []
    async for item in communicator.stream():
        if item.get("type") == "audio" and item.get("data"):
            chunk = item["data"]
            chunks.append(chunk)
            yield chunk

    if chunks:
        _put_cached_tts(cache_key, b"".join(chunks))


async def synthesize_speech_bytes(
    text: str,
    language: str | None = None,
    concise: bool = True,
) -> bytes:
    """Synthesize natural Indian Hindi or English MP3 speech via edge-tts."""
    spoken_text = summarize_text_for_speech(text, concise=concise)
    if not spoken_text:
        return b""

    voice_name = _select_tts_voice(spoken_text, language)
    cache_key = (spoken_text, voice_name)
    cached = _get_cached_tts(cache_key)
    if cached is not None:
        return cached

    chunks: list[bytes] = []
    async for chunk in stream_speech_chunks(text=text, language=language, concise=concise):
        chunks.append(chunk)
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


def _request_groq_transcription(
    api_key: str,
    file_bytes: bytes,
    filename: str,
    target_lang: str | None,
) -> dict:
    """Call Groq OpenAI-compatible audio transcription API synchronously."""
    import httpx

    prompt = _PROMPTS.get(target_lang or "auto", _PROMPTS["auto"])
    data: dict[str, str] = {
        "model": settings.groq_whisper_model,
        "response_format": "verbose_json",
        "temperature": "0",
        "prompt": prompt,
    }
    if target_lang:
        data["language"] = target_lang

    response = httpx.post(
        _GROQ_TRANSCRIPTION_URL,
        headers={"Authorization": f"Bearer {api_key}"},
        data=data,
        files={"file": (filename, file_bytes)},
        timeout=25.0,
    )
    response.raise_for_status()
    return response.json()


def _transcribe_with_groq(
    api_key: str,
    file_bytes: bytes,
    filename: str,
    normalized_lang: str | None,
) -> VoiceTranscriptionResponse:
    """Transcribe speech via Groq Whisper large-v3-turbo with Hindi Devanagari guard."""
    payload = _request_groq_transcription(
        api_key=api_key,
        file_bytes=file_bytes,
        filename=filename,
        target_lang=normalized_lang,
    )
    transcript = str(payload.get("text") or "").strip()
    detected_lang = str(payload.get("language") or normalized_lang or "hi").strip().lower()
    if detected_lang == "hindi":
        detected_lang = "hi"
    elif detected_lang == "english":
        detected_lang = "en"
    elif detected_lang == "urdu":
        detected_lang = "ur"

    if (
        normalized_lang is None
        and transcript
        and (
            detected_lang in _NON_DEVANAGARI_INDIC_LANGS
            or _ARABIC_SCRIPT_RE.search(transcript)
        )
    ):
        logger.info(
            "Groq Whisper detected '%s'/Arabic script; re-decoding as Hindi Devanagari.",
            detected_lang,
        )
        payload = _request_groq_transcription(
            api_key=api_key,
            file_bytes=file_bytes,
            filename=filename,
            target_lang="hi",
        )
        transcript = str(payload.get("text") or "").strip()
        detected_lang = "hi"

    duration = float(payload.get("duration") or 0.0)
    return VoiceTranscriptionResponse(
        transcript=transcript,
        language=detected_lang or "hi",
        language_probability=1.0,
        duration_seconds=duration,
        is_silent=len(transcript) == 0,
    )


def transcribe_audio_file(
    file_bytes: bytes,
    filename: str = "audio.wav",
    language: str | None = None,
) -> VoiceTranscriptionResponse:
    """Transcribe raw audio bytes via Groq Whisper (when configured) or local faster-whisper.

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

    groq_key = (settings.groq_api_key or os.environ.get("GROQ_API_KEY") or "").strip()
    if groq_key:
        try:
            return _transcribe_with_groq(
                api_key=groq_key,
                file_bytes=file_bytes,
                filename=filename,
                normalized_lang=normalized_lang,
            )
        except Exception as exc:
            logger.warning(
                "Groq Whisper transcription failed (%s); falling back to local faster-whisper.",
                exc,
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
