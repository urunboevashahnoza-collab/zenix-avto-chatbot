"""Овозли хабарни матнга айлантириш (ElevenLabs Speech-to-Text). Калит бўлмаса — None."""
import logging

import httpx

from . import config

log = logging.getLogger("stt")


async def transcribe(audio: bytes, filename: str = "voice.ogg") -> str | None:
    if not config.ELEVENLABS_API_KEY or not audio:
        return None
    try:
        async with httpx.AsyncClient(timeout=60) as client:
            resp = await client.post(
                "https://api.elevenlabs.io/v1/speech-to-text",
                headers={"xi-api-key": config.ELEVENLABS_API_KEY},
                data={"model_id": config.STT_MODEL},
                files={"file": (filename, audio)},
            )
        resp.raise_for_status()
        text = (resp.json().get("text") or "").strip()
        return text or None
    except Exception as exc:  # тармоқ ёки лимит хатоси
        log.error("STT хатоси: %s", exc)
        return None
