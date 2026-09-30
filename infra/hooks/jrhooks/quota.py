"""Model quota: match usages by model and SKU, compare with planned capacity per deployment."""

from __future__ import annotations

from dataclasses import dataclass

from jrhooks import engines

TEXT_PLAN = [
    # (deployment, model, capacity env key, default capacity, sku env key)
    ("chat", "gpt-6-luna", "JR_CHAT_CAPACITY", 200, "JR_TEXT_MODEL_SKU"),
    ("vision-judge", "gpt-6-sol", "JR_JUDGE_CAPACITY", 150, "JR_TEXT_MODEL_SKU"),
    ("chat-fallback", "gpt-6-sol", "JR_FALLBACK_CAPACITY", 100, "JR_TEXT_MODEL_SKU"),
    ("kb-model", "gpt-5.6-luna", "JR_KB_CAPACITY", 50, ""),
    ("embed", "text-embedding-3-large", "JR_EMBED_CAPACITY", 100, "JR_TEXT_MODEL_SKU"),
]


@dataclass(frozen=True)
class Demand:
    deployment: str
    model: str
    sku: str
    capacity: int
    region: str
    required: bool


@dataclass(frozen=True)
class QuotaResult:
    demand: Demand
    usage_name: str | None
    free: float | None
    status: str  # pass | warn | fail
    detail: str


def planned_demand(values: dict[str, str]) -> list[Demand]:
    ai = values.get("AZURE_AI_LOCATION") or "eastus2"
    vision = values.get("AZURE_VISION_LOCATION") or "eastus"
    text_sku = values.get("JR_TEXT_MODEL_SKU") or "GlobalStandard"
    out = [
        Demand(d, m, text_sku if sku_key else "GlobalStandard", int(values.get(k) or c), ai, True)
        for d, m, k, c, sku_key in TEXT_PLAN
    ]
    catalog = engines.load_catalog()
    settings = engines.compute(values, catalog=catalog)
    for e in catalog["engines"]:
        if e["engineId"] not in settings.enabled:
            continue
        region = vision if e["account"] == "eus" else ai
        out.append(
            Demand(
                e["deployment"],
                e["model"],
                "GlobalStandard",
                settings.capacities[e["deployment"]],
                region,
                e["flag"] == "always",
            )
        )
    return out


def usage_candidates(model: str, sku: str) -> list[str]:
    return [f"OpenAI.{sku}.{model}", f"AIServices.{sku}.{model}"]


def evaluate(
    demand: list[Demand],
    usages_by_region: dict[str, list[dict]],
    existing_capacity: dict[str, int] | None = None,
) -> list[QuotaResult]:
    """Existing capacity of our own deployments is added back so re-provision is a no-op."""
    existing_capacity = existing_capacity or {}
    results: list[QuotaResult] = []
    consumed: dict[tuple[str, str], float] = {}
    for d in demand:
        usages = {u["name"]["value"]: u for u in usages_by_region.get(d.region, [])}
        name = next((n for n in usage_candidates(d.model, d.sku) if n in usages), None)
        if name is None:
            results.append(QuotaResult(d, None, None, "warn", f"no usage entry for {d.model} ({d.sku}) in {d.region}"))
            continue
        u = usages[name]
        key = (d.region, name)
        free = (
            float(u["limit"])
            - float(u["currentValue"])
            + existing_capacity.get(d.deployment, 0)
            - consumed.get(key, 0.0)
        )
        consumed[key] = consumed.get(key, 0.0) + d.capacity
        if free >= d.capacity:
            status, detail = "pass", f"{d.capacity} of {free:g} free"
        elif d.required or free <= 0:
            status, detail = "fail", f"needs {d.capacity}, {free:g} free ({name})"
        else:
            status, detail = "warn", f"needs {d.capacity}, only {free:g} free ({name})"
        results.append(QuotaResult(d, name, free, status, detail))
    return results
