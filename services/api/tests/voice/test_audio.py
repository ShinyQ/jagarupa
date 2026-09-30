"""T033: audio validation on small in-memory clips (type, size, duration, silence, MP4 path)."""

from __future__ import annotations

import pytest

from app.core.errors import JrError
from app.voice import audio
from tests.voice.conftest import tone

ACCEPTED = ("audio/webm", "audio/ogg", "audio/mp4", "audio/mpeg", "audio/wav")


def check(data: bytes, mime: str, **kw):
    opts = {"accepted": ACCEPTED, "max_bytes": 2_097_152, "min_seconds": 1, "max_seconds": 60}
    opts.update(kw)
    return audio.validate(data, mime, **opts)


def code(exc: pytest.ExceptionInfo) -> str:
    return exc.value.code


def test_wav_passes_through_with_duration():
    result = check(tone(3.0), "audio/wav")
    assert result.mime == "audio/wav" and not result.transcoded
    assert 2900 <= result.duration_ms <= 3100


def test_ogg_opus_passes_through():
    result = check(tone(2.0, fmt="ogg", codec="libopus"), "audio/ogg;codecs=opus")
    assert result.mime == "audio/ogg" and not result.transcoded


def test_mp4_aac_is_transcoded_to_ogg_opus_in_memory():
    result = check(tone(2.0, fmt="mp4", codec="aac"), "audio/mp4")
    assert result.transcoded and result.mime == "audio/ogg" and result.input_mime == "audio/mp4"
    assert result.data[:4] == b"OggS"


def test_too_short():
    with pytest.raises(JrError) as exc:
        check(tone(0.4), "audio/wav")
    assert code(exc) == "VOICE_TOO_SHORT"


def test_too_long():
    with pytest.raises(JrError) as exc:
        check(tone(3.0), "audio/wav", max_seconds=1)
    assert code(exc) == "VOICE_TOO_LONG"


def test_silence_is_no_speech():
    with pytest.raises(JrError) as exc:
        check(tone(2.0, amplitude=0.0), "audio/wav")
    assert code(exc) == "VOICE_NO_SPEECH"


def test_unsupported_type():
    with pytest.raises(JrError) as exc:
        check(tone(2.0), "video/quicktime")
    assert code(exc) == "VOICE_FORMAT_UNSUPPORTED"


def test_undecodable_bytes():
    with pytest.raises(JrError) as exc:
        check(b"not audio at all" * 20, "audio/webm")
    assert code(exc) == "VOICE_FORMAT_UNSUPPORTED"


def test_oversized():
    with pytest.raises(JrError) as exc:
        check(tone(2.0), "audio/wav", max_bytes=1000)
    assert code(exc) == "VOICE_TOO_LARGE"
