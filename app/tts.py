"""Hindi summary speech synthesis via Gemini TTS (gemini-3.8-flash-tts)."""

from __future__ import annotations

import io
import re
import time
import wave

from google import genai
from google.genai import types

from app.config import Settings, get_settings
from app.gemini_client import GeminiCallError, _is_503_error
from app.logging_utils import log_event

TTS_FALLBACK_MODEL = "gemini-3.8-flash-lite-tts"


def ensure_wav_bytes(audio_bytes: bytes, mime_type: str | None = None) -> bytes:
    """Return valid RIFF WAV bytes, wrapping raw PCM L16 if needed."""
    if audio_bytes[:4] == b"RIFF":
        return audio_bytes

    sample_rate = 24000
    if mime_type:
        m = re.search(r"rate=(\d+)", mime_type)
        if m:
            sample_rate = int(m.group(1))

    buf = io.BytesIO()
    with wave.open(buf, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)  # 16-bit PCM
        wf.setframerate(sample_rate)
        wf.writeframes(audio_bytes)
    return buf.getvalue()


def synthesize_hindi_summary(
    summary_lines: list[str],
    *,
    case_id: str | None = None,
    settings: Settings | None = None,
) -> bytes:
    """Synthesize Hindi audio (WAV) for the 5-line owner summary. Never logs summary text."""
    settings = settings or get_settings()
    if not settings.gemini_api_key:
        raise GeminiCallError("GEMINI_API_KEY is not configured.")

    text = " ".join(line.strip() for line in summary_lines if line and line.strip())
    if not text:
        raise ValueError("Empty summary lines cannot be synthesized.")

    client = genai.Client(
        api_key=settings.gemini_api_key,
        http_options={"api_version": "v1beta"},
    )

    def _invoke(target_model: str):
        return client.models.generate_content(
            model=target_model,
            contents=[
                types.Content(
                    role="user",
                    parts=[
                        types.Part(
                            text=text,
                            speech_metadata=types.SpeechMetadata(
                                style="calm, clear, helpful Hindi voice"
                            ),
                        )
                    ],
                )
            ],
            config=types.GenerateContentConfig(
                response_modalities=["AUDIO"],
                speech_config=types.SpeechConfig(
                    voice_config=types.VoiceConfig(
                        prebuilt_voice_config=types.PrebuiltVoiceConfig(voice_name="Kore")
                    )
                ),
            ),
        )

    start = time.perf_counter()
    chosen_model = settings.model_tts
    fallback_used = False

    try:
        resp = _invoke(chosen_model)
    except Exception as first_exc:
        if not _is_503_error(first_exc):
            log_event(
                "gemini_tts_error",
                case_id=case_id,
                endpoint="draft_audio",
                model=chosen_model,
                error_type=type(first_exc).__name__,
            )
            raise GeminiCallError(f"Gemini TTS failed: {type(first_exc).__name__}") from first_exc

        time.sleep(1.0)
        try:
            resp = _invoke(chosen_model)
        except Exception as retry_exc:
            if not _is_503_error(retry_exc):
                raise GeminiCallError(f"Gemini TTS retry failed: {type(retry_exc).__name__}") from retry_exc
            chosen_model = TTS_FALLBACK_MODEL
            fallback_used = True
            try:
                resp = _invoke(chosen_model)
            except Exception as fb_exc:
                log_event(
                    "gemini_tts_error",
                    case_id=case_id,
                    endpoint="draft_audio",
                    model=chosen_model,
                    fallback_used=True,
                    error_type=type(fb_exc).__name__,
                )
                raise GeminiCallError(f"Gemini TTS fallback failed: {type(fb_exc).__name__}") from fb_exc

    part = resp.candidates[0].content.parts[0]
    wav_bytes = ensure_wav_bytes(part.inline_data.data, getattr(part.inline_data, "mime_type", None))
    log_event(
        "gemini_tts",
        case_id=case_id,
        endpoint="draft_audio",
        model=chosen_model,
        fallback_used=fallback_used,
        latency_ms=int((time.perf_counter() - start) * 1000),
    )
    return wav_bytes
