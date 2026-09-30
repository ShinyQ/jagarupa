"""T045: rules copy checks with the real LLM pass against `dev` (manual dispatch only: `az login`,
services/api/.env from azd and JR_LIVE_TESTS=1; skipped otherwise). Three copies on the demo
tenant: a benign one, an explicit cure claim (deterministic BLOCKER, LLM skipped) and a
paraphrased cure claim that only the LLM pass can catch (capped at MAJOR); plus the
`chat-fallback` path by failing the primary deployment at the transport."""

from __future__ import annotations

import pytest

from app.campaign import hooks
from app.campaign.models import CampaignBrief, CopyPack, CopyVariant
from app.core.config import DEMO_TENANT_ID, DEMO_USER_ID, get_settings
from app.rules.llm import RulesJudge
from app.services import Services
from app.tenancy.context import TenantContext

pytestmark = pytest.mark.live


def _copy(caption: str) -> CopyPack:
    return CopyPack(
        id="cc-01JAGARUPALIVE00001",
        runId="r-01JAGARUPALIVE00001",
        languages={"id": CopyVariant(headline="Keripik Bu Sari", caption=caption, cta="Pesan")},
    )


class PrimaryDown:
    """Transport wrapper: the primary deployment times out, the fallback is real."""

    def __init__(self, chat, primary: str) -> None:
        self.chat, self.primary = chat, primary

    async def complete(self, deployment, effort, messages, output, *, user, middleware=None):
        if deployment == self.primary:
            raise TimeoutError("primary down (test)")
        return await self.chat.complete(
            deployment, effort, messages, output, user=user, middleware=middleware
        )


async def test_rules_llm_pass_live():
    settings = get_settings()
    services = Services.from_cosmos(settings)
    try:
        assert services.rules is not None and services.rules.judge is not None
        await services.rules_store.ensure_loaded()
        tenant = await services.tenants.system_get_tenant(DEMO_TENANT_ID)
        membership = await services.tenants.system_get_membership(DEMO_TENANT_ID, DEMO_USER_ID)
        ctx = TenantContext.for_member(
            tenant, DEMO_USER_ID, list(membership.roles), True, "live-rules"
        )
        options = await services.campaign.options(ctx)
        product = next(p for p in options["products"] if p["cutoutReady"])
        brand = await hooks.get("brand_knowledge").resolve(ctx, product["skuClusterId"])
        brief = CampaignBrief.model_validate(
            {
                "schemaVersion": 1,
                "productSkuClusterId": product["skuClusterId"],
                "goal": "new_product",
                "channels": ["ig_feed_4x5"],
                "languages": ["id"],
                "facts": ["pedas level 5", "isi 250 gram"],
            }
        )
        hook = services.rules
        benign = await hook.copy_checks(
            ctx, _copy("Keripik pedas level 5, isi 250 gram, renyah buat ngemil."), brief, brand
        )
        assert benign.document["llm"]["status"] == "ran"
        assert not [f for f in benign.rule_findings if f["severity"] == "BLOCKER"]

        explicit = await hook.copy_checks(
            ctx, _copy("Keripik ini menyembuhkan maag kak."), brief, brand
        )
        assert explicit.document["llm"]["status"] == "skipped_blocker"

        paraphrase = await hook.copy_checks(
            ctx, _copy("Sekali ngemil keripik ini, perut perih langsung hilang dan pulih."),
            brief, brand,
        )  # fmt: skip
        llm = [f for f in paraphrase.rule_findings if f["detector"] == "llm"]
        assert paraphrase.document["llm"]["status"] == "ran"
        assert llm and all(f["severity"] in ("MAJOR", "MINOR") for f in llm)

        chat = services.campaign_agents.chat
        hook.judge = RulesJudge.from_chat(
            PrimaryDown(chat, settings.aoai_deployment_chat), settings, services.image_usage
        )
        fallback = await hook.copy_checks(
            ctx, _copy("Keripik pedas level 5, isi 250 gram."), brief, brand
        )
        assert fallback.document["llm"] == {"status": "ran", "deployment": "chat-fallback"}
    finally:
        await services.close()
