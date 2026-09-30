"""In-memory audio validation and conversion (T027, FR-008, FR-011).

PyAV decodes the uploaded bytes from a `BytesIO` (never a file), measures the decoded duration and
the RMS level, and converts containers Speech fast transcription may not accept (MP4 AAC, MPEG,
anything that is not Ogg/WebM Opus or WAV) to Ogg Opus 16 kHz mono. Buffers are dropped in
`finally`; nothing is written to disk, Blob or logs.
"""

from __future__ import annotations

import io
import logging
from dataclasses import dataclass

from app.core.errors import JrError

logger = logging.getLogger(__name__)

# Speech fast transcription accepts these directly; everything else is transcoded.
PASSTHROUGH_MIME = frozenset({"audio/webm", "audio/ogg", "audio/wav"})
SILENCE_RMS = 0.003
TARGET_RATE = 16000


@dataclass
class DecodedAudio:
    data: bytes
    mime: str
    duration_ms: int
    rms: float
    transcoded: bool
    input_mime: str
    bytes_in: int


def base_mime(content_type: str | None) -> str:
    return (content_type or "").split(";")[0].strip().lower()


def _decode(data: bytes) -> tuple[float, float]:
    """(duration seconds, RMS level 0..1) of the first audio stream."""
    import av
    import numpy as np

    buffer = io.BytesIO(data)
    try:
        with av.open(buffer, mode="r") as container:
            stream = next((s for s in container.streams if s.type == "audio"), None)
            if stream is None:
                raise JrError("VOICE_FORMAT_UNSUPPORTED")
            samples = 0
            rate = stream.codec_context.sample_rate or stream.rate or TARGET_RATE
            square = 0.0
            count = 0
            for frame in container.decode(stream):
                array = frame.to_ndarray().astype("float32")
                if frame.format.name.startswith(("s16",)):
                    array = array / 32768.0
                elif frame.format.name.startswith(("s32",)):
                    array = array / 2147483648.0
                samples += frame.samples
                square += float(np.sum(array * array))
                count += int(array.size)
                del array
            duration = samples / float(rate) if rate else 0.0
            rms = (square / count) ** 0.5 if count else 0.0
            return duration, rms
    finally:
        buffer.close()


def _to_ogg_opus(data: bytes) -> bytes:
    import av

    source = io.BytesIO(data)
    target = io.BytesIO()
    try:
        with av.open(source, mode="r") as inp, av.open(target, mode="w", format="ogg") as out:
            stream = next(s for s in inp.streams if s.type == "audio")
            encoder = out.add_stream("libopus", rate=48000)
            encoder.layout = "mono"
            resampler = av.AudioResampler(format="s16", layout="mono", rate=48000)
            for frame in inp.decode(stream):
                for converted in resampler.resample(frame):
                    for packet in encoder.encode(converted):
                        out.mux(packet)
            for converted in resampler.resample(None):
                for packet in encoder.encode(converted):
                    out.mux(packet)
            for packet in encoder.encode(None):
                out.mux(packet)
        return target.getvalue()
    finally:
        source.close()
        target.close()


def validate(
    data: bytes,
    content_type: str | None,
    *,
    accepted: tuple[str, ...],
    max_bytes: int,
    min_seconds: int,
    max_seconds: int,
) -> DecodedAudio:
    """Check type, size, decoded duration and silence; convert when needed. Raises coded
    `JrError`s (`VOICE_FORMAT_UNSUPPORTED`, `VOICE_TOO_LARGE`, `VOICE_TOO_SHORT`,
    `VOICE_TOO_LONG`, `VOICE_NO_SPEECH`)."""
    mime = base_mime(content_type)
    if mime not in accepted:
        raise JrError("VOICE_FORMAT_UNSUPPORTED", details={"accepted": list(accepted)})
    if len(data) > max_bytes:
        raise JrError("VOICE_TOO_LARGE", details={"maxBytes": max_bytes})
    if not data:
        raise JrError("VOICE_TOO_SHORT", details={"minSeconds": min_seconds})
    try:
        duration, rms = _decode(data)
    except JrError:
        raise
    except Exception as exc:  # noqa: BLE001 - any decoder failure is an unsupported upload
        logger.info("voice audio decode failed: %s", type(exc).__name__)
        raise JrError("VOICE_FORMAT_UNSUPPORTED", details={"accepted": list(accepted)}) from exc
    if duration < min_seconds:
        raise JrError("VOICE_TOO_SHORT", details={"minSeconds": min_seconds})
    if duration > max_seconds + 1:
        raise JrError("VOICE_TOO_LONG", details={"maxSeconds": max_seconds})
    if rms < SILENCE_RMS:
        raise JrError("VOICE_NO_SPEECH")
    transcoded = mime not in PASSTHROUGH_MIME
    payload = data
    out_mime = mime
    if transcoded:
        try:
            payload = _to_ogg_opus(data)
        except Exception as exc:  # noqa: BLE001 - conversion failure is an unsupported upload
            logger.info("voice audio transcode failed: %s", type(exc).__name__)
            raise JrError("VOICE_FORMAT_UNSUPPORTED", details={"accepted": list(accepted)}) from exc
        out_mime = "audio/ogg"
    return DecodedAudio(
        data=payload,
        mime=out_mime,
        duration_ms=int(round(duration * 1000)),
        rms=rms,
        transcoded=transcoded,
        input_mime=mime,
        bytes_in=len(data),
    )
