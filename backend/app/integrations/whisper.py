"""
Cliente OpenAI Whisper (transcriptions) — recebe bytes do áudio.
"""
import httpx

from app.core.config import settings


class WhisperTranscriptionError(Exception):
    """Erro na transcrição via Whisper."""


# content-type -> (filename, mime para multipart)
_AUDIO_CT_MAP = {
    "audio/webm": ("audio.webm", "audio/webm"),
    "audio/mpeg": ("audio.mp3", "audio/mpeg"),
    "audio/mp4": ("audio.mp4", "audio/mp4"),
    "audio/ogg": ("audio.ogg", "audio/ogg"),
    "audio/m4a": ("audio.m4a", "audio/m4a"),
    "audio/x-m4a": ("audio.m4a", "audio/m4a"),
    "audio/wav": ("audio.wav", "audio/wav"),
}


class WhisperClient:
    BASE_URL = "https://api.openai.com/v1/audio/transcriptions"

    async def transcribe_bytes(self, audio_bytes: bytes, content_type: str) -> str:
        if not (settings.OPENAI_API_KEY or "").strip():
            raise WhisperTranscriptionError("OPENAI_API_KEY não configurada")

        fn, mime = _AUDIO_CT_MAP.get(
            (content_type or "").split(";")[0].strip().lower(),
            ("audio.m4a", "audio/m4a"),
        )

        try:
            async with httpx.AsyncClient(timeout=120.0) as client:
                response = await client.post(
                    self.BASE_URL,
                    headers={"Authorization": f"Bearer {settings.OPENAI_API_KEY}"},
                    files={"file": (fn, audio_bytes, mime)},
                    data={
                        "model": "whisper-1",
                        "language": "pt",
                        "response_format": "text",
                    },
                )
                response.raise_for_status()
                return (response.text or "").strip()
        except httpx.HTTPStatusError as e:
            raise WhisperTranscriptionError(
                f"Whisper HTTP {e.response.status_code}: {e.response.text[:500]}"
            ) from e
        except Exception as e:
            raise WhisperTranscriptionError(f"Erro no Whisper: {e}") from e
