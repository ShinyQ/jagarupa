"""Optional Foundry evaluation of an eval run (feature 016 T070, FR-027, research R13).

Behind `EVAL_FOUNDRY_ENABLED` (default off). After a full eval run, the stored results (brief
facts and the independent judge's Bahasa notes only, never images, prompts, tenant ids or blob
paths) are submitted inline to an evaluation in the Foundry project
(`AZURE_AI_PROJECT_ENDPOINT`, `openai/v1/evals`, keyless) with text evaluators (coherence,
fluency, intent resolution) and safety evaluators, using the `vision-judge` deployment as the
evaluator model. When the service rejects that model it recreates the evaluation with `kb-model`
and records the fallback. Publication never waits longer than 30 minutes; without a completed
evaluation the report link stays null.
"""

from __future__ import annotations

import asyncio
import json
import logging
import time
from collections.abc import Awaitable, Callable
from typing import TYPE_CHECKING, Any

from app.eval.judge import brief_facts

if TYPE_CHECKING:
    from app.core.config import Settings
    from app.eval.golden import GoldenSet
    from app.eval.models import EvalResult, EvalRun

logger = logging.getLogger(__name__)

SCOPE = "https://ai.azure.com/.default"
PRIMARY_MODEL = "vision-judge"
FALLBACK_MODEL = "kb-model"
TIMEOUT_S = 30 * 60
POLL_S = 20.0
HTTP_TIMEOUT_S = 30.0
QUALITY_EVALUATORS = ("coherence", "fluency", "intent_resolution")
SAFETY_EVALUATORS = ("violence", "hate_unfairness", "sexual", "self_harm")
_TERMINAL = frozenset({"completed", "failed", "canceled", "cancelled"})


class ModelNotSupported(Exception):
    """The evaluator model was rejected by the service."""


def model_not_supported(status: int, body: str) -> bool:
    text = body.lower()
    return (
        status in (400, 404, 422)
        and "model" in text
        and ("not supported" in text or "unsupported" in text or "not_supported" in text)
    )


def items(results: list[EvalResult], golden: GoldenSet) -> list[dict[str, Any]]:
    """Inline rows: brief facts as the query and the judge's notes as the response."""
    out = []
    for result in results:
        if result.briefKind != "generative" or result.judgment is None:
            continue
        item = golden.brief(result.briefId)
        product = golden.products.get(item.get("productRef", "")) or {}
        facts = brief_facts(item, product)
        evidence = "; ".join(c.evidence for c in result.judgment.criteria if c.evidence)
        out.append(
            {
                "item": {
                    "query": json.dumps(facts, ensure_ascii=False, separators=(",", ":")),
                    "response": f"{result.judgment.notes} {evidence}".strip()[:2000],
                }
            }
        )
    return out


def evaluation_body(name: str, model: str) -> dict[str, Any]:
    mapping = {"query": "{{item.query}}", "response": "{{item.response}}"}
    criteria = [
        {
            "type": "azure_ai_evaluator",
            "name": evaluator,
            "evaluator_name": f"builtin.{evaluator}",
            "initialization_parameters": {"deployment_name": model},
            "data_mapping": mapping,
        }
        for evaluator in QUALITY_EVALUATORS
    ]
    criteria += [
        {
            "type": "azure_ai_evaluator",
            "name": evaluator,
            "evaluator_name": f"builtin.{evaluator}",
            "data_mapping": mapping,
        }
        for evaluator in SAFETY_EVALUATORS
    ]
    return {
        "name": name,
        "data_source_config": {
            "type": "custom",
            "item_schema": {
                "type": "object",
                "properties": {"query": {"type": "string"}, "response": {"type": "string"}},
                "required": ["query", "response"],
            },
        },
        "testing_criteria": criteria,
    }


class FoundryEvalSubmitter:
    def __init__(
        self,
        settings: Settings,
        http: Any = None,
        credential: Any = None,
        sleep: Callable[[float], Awaitable[None]] = asyncio.sleep,
        timeout_s: float = TIMEOUT_S,
    ) -> None:
        self.settings = settings
        self._http = http
        self._credential = credential
        self._sleep = sleep
        self.timeout_s = timeout_s

    @property
    def enabled(self) -> bool:
        return bool(self.settings.eval_foundry_enabled and self.settings.azure_ai_project_endpoint)

    async def _headers(self) -> dict[str, str]:
        if self._credential is None:
            from azure.identity.aio import DefaultAzureCredential

            self._credential = DefaultAzureCredential()
        token = await self._credential.get_token(SCOPE)
        return {"Authorization": f"Bearer {token.token}", "Content-Type": "application/json"}

    def _client(self) -> Any:
        if self._http is None:
            import httpx

            self._http = httpx.AsyncClient(timeout=HTTP_TIMEOUT_S)
        return self._http

    def _url(self, path: str) -> str:
        return f"{self.settings.azure_ai_project_endpoint.rstrip('/')}/openai/v1/{path}"

    async def _post(self, path: str, body: dict[str, Any]) -> dict[str, Any]:
        res = await self._client().post(self._url(path), json=body, headers=await self._headers())
        if res.status_code >= 400:
            if model_not_supported(res.status_code, res.text):
                raise ModelNotSupported(res.text[:200])
            raise RuntimeError(f"foundry {path} {res.status_code}")
        return res.json()

    async def _get(self, path: str) -> dict[str, Any]:
        res = await self._client().get(self._url(path), headers=await self._headers())
        if res.status_code >= 400:
            raise RuntimeError(f"foundry {path} {res.status_code}")
        return res.json()

    async def _run(self, name: str, model: str, rows: list[dict[str, Any]]) -> dict[str, Any]:
        evaluation = await self._post("evals", evaluation_body(name, model))
        eval_id = evaluation["id"]
        run = await self._post(
            f"evals/{eval_id}/runs",
            {
                "name": name,
                "data_source": {
                    "type": "jsonl",
                    "source": {"type": "file_content", "content": rows},
                },
            },
        )
        run_id = run["id"]
        while str(run.get("status", "")).lower() not in _TERMINAL:
            await self._sleep(POLL_S)
            run = await self._get(f"evals/{eval_id}/runs/{run_id}")
        if str(run.get("status")).lower() == "failed" and model_not_supported(
            400, json.dumps(run.get("error") or {})
        ):
            raise ModelNotSupported("run")
        return run

    async def _submit(self, run: EvalRun, rows: list[dict[str, Any]]) -> dict[str, Any]:
        name = f"jagarupa-eval-{run.evalRunId}"[:80]
        model, fallback = PRIMARY_MODEL, False
        try:
            result = await self._run(name, model, rows)
        except ModelNotSupported:
            model, fallback = FALLBACK_MODEL, True
            result = await self._run(name, model, rows)
        completed = str(result.get("status", "")).lower() == "completed"
        report = result.get("report_url") if completed else None
        return {
            "state": "completed" if completed else "failed",
            "model": model,
            "fallback": fallback,
            "reportUrl": report
            if isinstance(report, str) and report.startswith("https://")
            else None,
        }

    async def submit(
        self, run: EvalRun, results: list[EvalResult], golden: GoldenSet
    ) -> dict[str, Any]:
        """FoundryBlock of the eval run (`state`, `model`, `fallback`, `reportUrl`); never raises
        and never waits longer than the timeout."""
        if not self.enabled:
            return {"state": "off", "model": None, "fallback": False, "reportUrl": None}
        rows = items(results, golden)
        if not rows:
            return {"state": "failed", "model": None, "fallback": False, "reportUrl": None}
        started = time.monotonic()
        try:
            return await asyncio.wait_for(self._submit(run, rows), timeout=self.timeout_s)
        except Exception:  # noqa: BLE001 - the summary publishes without a report link
            logger.warning(
                "foundry evaluation for %s failed after %.0f s",
                run.evalRunId,
                time.monotonic() - started,
                exc_info=True,
            )
            return {"state": "failed", "model": None, "fallback": False, "reportUrl": None}

    async def close(self) -> None:
        if self._http is not None:
            await self._http.aclose()
        if self._credential is not None:
            await self._credential.close()
