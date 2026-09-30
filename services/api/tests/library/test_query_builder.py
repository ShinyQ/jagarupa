"""T014: the library query builder cannot run without a tenant and cannot be broken out of."""

from __future__ import annotations

import re

import pytest

from app.library.ports import AssetFilter
from app.library.search.query_builder import LibrarySearchQuery, odata_string
from app.tenancy.context import TenantContext
from app.tenancy.models import Tenant

TENANT = "t-umkm-alpha"


def ctx_for(tenant_id: str) -> TenantContext:
    tenant = Tenant.model_construct(tenant_id=tenant_id)
    return TenantContext(tenant_id=tenant_id, user_id="u-alpha", tenant=tenant)


def literals_balanced(expr: str) -> bool:
    """True when every string literal is closed (escaped quotes are doubled)."""
    return re.fullmatch(r"(?:[^']|'(?:[^']|'')*')*", expr) is not None


def all_variants(ctx: TenantContext) -> list[LibrarySearchQuery]:
    return [
        LibrarySearchQuery.user_search(ctx, "sambal"),
        LibrarySearchQuery.user_search(ctx, "x", flt=AssetFilter(categories=("product",))),
        LibrarySearchQuery.similar(ctx, image_vector=[0.1, 0.2]),
        LibrarySearchQuery.similar(ctx, text="sambal", categories=("logo",)),
        LibrarySearchQuery.composition_eligible(ctx, text="sambal"),
        LibrarySearchQuery.by_ids(ctx, ["la-0123456789AB"]),
    ]


def test_cannot_build_without_context():
    with pytest.raises(TypeError):
        LibrarySearchQuery(None)  # type: ignore[arg-type]
    with pytest.raises(TypeError):
        LibrarySearchQuery.user_search("t-umkm-alpha", "x")  # type: ignore[arg-type]
    with pytest.raises(TypeError):
        LibrarySearchQuery()  # type: ignore[call-arg]


def test_tenant_filter_first_in_every_variant():
    for query in all_variants(ctx_for(TENANT)):
        assert query.filter.startswith(f"tenantId eq '{TENANT}' and kind eq 'library'")
        assert query.tenant_id == TENANT
        assert literals_balanced(query.filter)


def test_user_search_is_primary_only_and_eligibility_clause():
    user = LibrarySearchQuery.user_search(ctx_for(TENANT), "sambal")
    assert "isPrimary eq true" in user.filter
    assert user.semantic and user.search_text == "sambal" and user.vector_text == "sambal"
    eligible = LibrarySearchQuery.composition_eligible(ctx_for(TENANT), text="sambal")
    for clause in (
        "status eq 'ready'",
        "isPrimary eq true",
        "safetyStatus eq 'pass'",
        "(consentStatus eq 'not_applicable' or consentStatus eq 'granted')",
    ):
        assert clause in eligible.filter


@pytest.mark.parametrize(
    "tenant_id",
    ["t-x' or 1 eq 1 or tenantId eq 't-other", "T-UPPER", "t-a", "tenant", "t-ok') or (true"],
)
def test_invalid_tenant_ids_are_refused(tenant_id: str):
    with pytest.raises(ValueError):
        LibrarySearchQuery.user_search(ctx_for(tenant_id), "x")


def test_quotes_in_filter_values_cannot_break_out():
    evil = "sku-1' or tenantId eq 't-umkm-bravo"
    query = LibrarySearchQuery.user_search(
        ctx_for(TENANT), "it's", flt=AssetFilter(sku_cluster_id=evil)
    )
    assert f"skuClusterId eq {odata_string(evil)}" in query.filter
    assert "'sku-1'' or tenantId eq ''t-umkm-bravo'" in query.filter
    assert literals_balanced(query.filter)
    unquoted = re.sub(r"'(?:[^']|'')*'", "''", query.filter)
    assert unquoted.count("tenantId eq") == 1

    excluded = LibrarySearchQuery.similar(ctx_for(TENANT), text="x", exclude_ids=["la-a' or 'b"])
    assert "id ne 'la-a'' or ''b'" in excluded.filter
    assert literals_balanced(excluded.filter)


def test_enum_values_are_restricted():
    with pytest.raises(ValueError):
        LibrarySearchQuery.similar(ctx_for(TENANT), text="x", categories=("product' or 'x",))
    with pytest.raises(ValueError):
        LibrarySearchQuery.user_search(
            ctx_for(TENANT), "x", flt=AssetFilter(quality_band="good' or 'a")
        )
    with pytest.raises(ValueError):
        LibrarySearchQuery.user_search(ctx_for(TENANT), "x", flt=AssetFilter(consent="x"))
