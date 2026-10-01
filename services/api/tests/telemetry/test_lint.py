"""T012 (016 FR-041): the telemetry lint flags unknown names, deprecated aliases, tier attributes
and forbidden fragments in api and web sources, and ignores tracer, span and event names."""

from __future__ import annotations

from pathlib import Path

from scripts.lint_telemetry_attributes import Registry, lint, main

PY_OK = '''
from opentelemetry import trace

_tracer = trace.get_tracer("jagarupa.api.sample")


def emit(span, tenant):
    with _tracer.start_as_current_span("jagarupa.library.ingest") as current:
        current.set_attribute("jagarupa.tenant", tenant)
        current.set_attributes({"jagarupa.cost_usd": 0.1, "image.engine_id": "gpt-image-2"})
        attributes(jagarupa__loop=1, gen_ai__usage__input_tokens=5)
        logger.info("jagarupa.mcp.fallback tool=%s", "x")
'''

PY_BAD = '''
def emit(span):
    span.set_attribute("jagarupa.tier", "gold")
    span.set_attributes({"jagarupa.cost": 1.0, "jagarupa.brief_text": "x"})
    attributes(jagarupa__iteration=2, jagarupa__made_up=1)
    attrs["gen_ai.prompt"] = "hi"
'''

TS_OK = """
span.setAttribute("jagarupa.tenant", tenantId);
const labels = { "jagarupa.run": runId, "http.request.method": "GET" };
switch (event.type) { case "image.generated": break; }
tracer.startSpan("jagarupa.demo_refused");
"""

TS_BAD = """
span.setAttribute("jagarupa.tenant_id", tenantId);
const attrs = { "jagarupa.caption_url": url };
"""


def write(tmp_path: Path, name: str, text: str) -> Path:
    path = tmp_path / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, "utf-8")
    return path


def test_clean_sources_pass(tmp_path):
    write(tmp_path, "ok.py", PY_OK)
    write(tmp_path, "ok.ts", TS_OK)
    assert lint([tmp_path]) == []
    assert main([str(tmp_path)]) == 0


def test_bad_python_names_fail(tmp_path):
    path = write(tmp_path, "bad.py", PY_BAD)
    messages = [f.message for f in lint([path])]
    joined = "\n".join(messages)
    assert "forbidden attribute 'jagarupa.tier'" in joined
    assert "deprecated alias 'jagarupa.cost', use 'jagarupa.cost_usd'" in joined
    assert "deprecated alias 'jagarupa.iteration'" in joined
    assert "forbidden fragment text" in joined
    assert "unknown attribute 'jagarupa.made_up'" in joined
    assert "forbidden fragment prompt" in joined
    assert len(messages) == 6
    assert main([str(path)]) == 1


def test_bad_web_names_fail(tmp_path):
    path = write(tmp_path, "bad.tsx", TS_BAD)
    messages = [f.message for f in lint([path])]
    assert any("deprecated alias 'jagarupa.tenant_id'" in m for m in messages)
    assert any("forbidden fragment caption, url" in m for m in messages)


def test_skips_generated_tests_and_node_modules(tmp_path):
    for rel in ("node_modules/x.ts", "tests/test_x.py", "app/telemetry/attributes_gen.py"):
        write(tmp_path, rel, PY_BAD if rel.endswith(".py") else TS_BAD)
    assert lint([tmp_path]) == []


def test_registry_has_no_tier_and_knows_canonical_core():
    registry = Registry.load()
    assert "jagarupa.tier" in registry.forbidden_names
    for name in ("jagarupa.tenant", "jagarupa.cost_usd_total", "jagarupa.eval_run"):
        assert registry.problem(name) is None
