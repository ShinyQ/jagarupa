"""016 T016: the eval context is built only from configuration (system actor `svc-eval`); the 001
request path never yields a system context and never acts for the eval tenant."""

from __future__ import annotations

import pytest

from app.core.caller_auth import CallerIdentity
from app.core.errors import JrError
from app.eval.context import EVAL_USER_ID, EvalContext
from app.tenancy.context import resolve_tenant_context
from app.tenancy.models import Membership, Tenant
from tests.conftest import TENANT_A, USER_A, build_env


async def test_eval_context_from_settings_only():
    env = await build_env()
    try:
        with pytest.raises(JrError) as missing:
            await EvalContext.build(env.services.settings, env.tenants)
        assert missing.value.code == "EVAL_DATASET_NOT_RUNNABLE"
        tenant = Tenant(tenant_id="t-jr-eval", display_name="JagaRupa Eval", plan="eval")
        await env.tenants.system_create_tenant(
            tenant, Membership(tenant_id="t-jr-eval", user_id="u-evil")
        )
        ctx = await EvalContext.build(env.services.settings, env.tenants)
        assert (ctx.tenant_id, ctx.user_id, ctx.system) == ("t-jr-eval", EVAL_USER_ID, True)
        assert "runs.start" in ctx.permissions and not ctx.demo
    finally:
        await env.services.runs.shutdown()


async def test_request_path_never_builds_system_or_eval_contexts():
    env = await build_env()
    try:
        caller = CallerIdentity(USER_A, TENANT_A, False, "req", "oid")
        ctx = await resolve_tenant_context(env.services, caller, "GET", "/api/v1/me")
        assert ctx.system is False
        # Even an active membership in the eval tenant cannot yield a request context for it.
        tenant = Tenant(tenant_id="t-jr-eval", display_name="JagaRupa Eval", plan="eval")
        await env.tenants.system_create_tenant(
            tenant, Membership(tenant_id="t-jr-eval", user_id="u-evil")
        )
        with pytest.raises(JrError) as refused:
            await resolve_tenant_context(
                env.services, CallerIdentity("u-evil", "t-jr-eval", False, "r", "o"), "GET", "/x"
            )
        assert refused.value.code == "TENANT_FORBIDDEN"
    finally:
        await env.services.runs.shutdown()
