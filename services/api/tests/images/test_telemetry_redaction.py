"""T045: spans never carry prompt text, base64 or signed URLs."""

from __future__ import annotations

import pytest

from app.images.telemetry import attributes


def test_redaction_and_whitelist():
    attrs = attributes(
        image__engine_id="gpt-image-2",
        image__size_requested="1088x1088",
        image__fallback_from="https://blob/x.png?sig=abc",
        image__model="A" * 200,
        image__deployment="iVBORw0KGgo" + "A" * 100,
    )
    assert attrs["image.engine_id"] == "gpt-image-2"
    assert attrs["image.fallback_from"] == attrs["image.model"] == "[redacted]"
    assert attrs["image.deployment"] == "[redacted]"
    with pytest.raises(ValueError):
        attributes(image__prompt="a wooden table")


async def test_render_spans_have_no_prompt(env, monkeypatch):
    seen: list[dict] = []
    import app.images.service as service

    real = service.image_span

    def spy(name, **attrs):
        seen.append(attrs)
        return real(name, **attrs)

    monkeypatch.setattr(service, "image_span", spy)
    from tests.images.probe_helpers import run_probe

    async with env.client_for() as client:
        _, run = await run_probe(env, client)
    assert run["state"] == "succeeded" and seen
    for attrs in seen:
        for value in attrs.values():
            assert "wooden" not in str(value) and "sig=" not in str(value)
