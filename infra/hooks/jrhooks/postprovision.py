"""Post-provision runner (FR-037, research R10).

Runs the ordered core steps in `jrhooks/steps/`, then extension modules in
`infra/hooks/postprovision.d/NN-*.py` (each exposes `run(ctx) -> dict`). Every result is validated
against `infra/contracts/postprovision-step.schema.json`. Later steps run even when one fails; the
exit code is non-zero if any step failed.
"""

from __future__ import annotations

import importlib.util
import json
import os
import sys
import time
import traceback
from collections.abc import Callable
from pathlib import Path

import jsonschema

from jrhooks import CONTRACTS_DIR, INFRA_DIR, context

CORE_STEPS = [
    "00_wait_rbac",
    "10_blocklists",
    "20_search_index",
    "30_knowledge",
    "40_connections",
    "90_seed",
]
SUMMARY_STEP = "99_summary"
EXTENSION_DIR = INFRA_DIR / "hooks" / "postprovision.d"
STEPS_DIR = Path(__file__).resolve().parent / "steps"


def result(step: str, status: str, summary: str, started: float, **extra) -> dict:
    out = {"step": step, "owner": extra.pop("owner", "002-infra-deploy"), "status": status, "summary": summary[:300]}
    out.update({k: v for k, v in extra.items() if v not in (None, "")})
    out["durationMs"] = int((time.monotonic() - started) * 1000)
    return out


def _schema() -> dict:
    return json.loads((CONTRACTS_DIR / "postprovision-step.schema.json").read_text())


def _load(path: Path, module_name: str) -> Callable:
    spec = importlib.util.spec_from_file_location(module_name, path)
    if spec is None or spec.loader is None:
        raise ImportError(f"cannot load {path.name}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.run


def _core(name: str) -> Callable:
    return _load(STEPS_DIR / f"{name}.py", f"jrhooks_step_{name}")


def _extensions() -> list[tuple[str, Callable]]:
    return [
        (path.stem, _load(path, f"jr_ext_{path.stem.replace('-', '_')}"))
        for path in sorted(EXTENSION_DIR.glob("[0-9][0-9]-*.py"))
    ]


def run_steps(ctx: context.Context, steps: list[tuple[str, Callable]]) -> list[dict]:
    validator = jsonschema.Draft202012Validator(_schema())
    results: list[dict] = []
    ctx.results = results  # type: ignore[attr-defined]
    for name, fn in steps:
        started = time.monotonic()
        step_id = name.replace("-", "_")
        try:
            res = fn(ctx)
        except Exception as exc:  # a failing step never stops the next ones
            detail = f"{type(exc).__name__}: {str(exc)[:200]}"
            traceback.print_exc(limit=1, file=sys.stderr)
            res = result(step_id, "fail", detail, started)
        errors = [e.message for e in validator.iter_errors(res)]
        if errors:
            res = result(step_id, "fail", f"invalid step result: {errors[0]}", started)
        results.append(res)
        print(f"  {res['status'].upper():4}  {res['step']:<18} {res['summary']}", flush=True)
    return results


def main(argv: list[str] | None = None) -> int:
    argv = argv if argv is not None else sys.argv[1:]
    ctx = context.load()
    # Extension steps read settings from the process environment (azd sets it when run as a hook).
    for key, value in ctx.values.items():
        os.environ.setdefault(key, value)
    if ctx.keys_mode:
        # Keys mode: api scripts run by the steps read their keys from this process env only.
        from jrhooks.azure import keys_env

        os.environ.update(keys_env(ctx.values))
    ctx.recreate_index = "--recreate-index" in argv  # type: ignore[attr-defined]
    print("\nJagaRupa post-provision")
    steps = [(n, _core(n)) for n in CORE_STEPS] + _extensions() + [(SUMMARY_STEP, _core(SUMMARY_STEP))]
    results = run_steps(ctx, steps)
    failed = [r for r in results if r["status"] == "fail"]
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
