"""Spike S12 (015 T001): Speech fast transcription for id-ID and en-US on the configured endpoint
with the api identity (keyless), WebM and MP4 input and a phrase list. Operator tool, manual only.
Usage: `uv run python -m scripts.spike_speech <clip.webm> [<clip.mp4> ...]`. Prints latency,
confidence and whether phrase-list terms appear; record the results in docs/research/99-synthesis.md
and decide JR_DEPLOY_SPEECH_DEDICATED."""

from __future__ import annotations

import asyncio
import sys
from pathlib import Path

PHRASES = ["flash sale", "free ongkir", "COD", "Shopee", "Harbolnas", "12.12"]


async def main(paths: list[str]) -> int:
    from app.core.config import get_settings
    from app.voice import audio
    from app.voice.config import load_voice_config
    from app.voice.speech_client import AzureSpeechClient

    settings = get_settings()
    config = load_voice_config()
    client = AzureSpeechClient(
        settings.azure_speech_endpoint, api_version=settings.speech_api_version
    )
    try:
        for raw in paths:
            path = Path(raw)
            mime = {
                ".webm": "audio/webm",
                ".ogg": "audio/ogg",
                ".mp4": "audio/mp4",
                ".m4a": "audio/mp4",
                ".wav": "audio/wav",
            }[path.suffix.lower()]
            decoded = audio.validate(
                path.read_bytes(),
                mime,
                accepted=config.accepted_mime,
                max_bytes=config.max_bytes,
                min_seconds=config.min_seconds,
                max_seconds=config.max_seconds,
            )
            for locale in ("id-ID", "en-US"):
                result = await client.transcribe(decoded.data, decoded.mime, locale, PHRASES, 30)
                hits = [p for p in PHRASES if p.lower() in result.text.lower()]
                print(
                    f"{path.name} {locale}: {result.latency_ms} ms, confidence "
                    f"{result.confidence}, retries {result.retries}, phrases {hits}"
                )
    finally:
        await client.close()
    return 0


if __name__ == "__main__":
    sys.exit(asyncio.run(main(sys.argv[1:])))
