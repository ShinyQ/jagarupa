"""Composer slice wiring (T016): builds the Composer hook and the listing pack export service and
registers the hook with the 006 registry (it replaces the default Composer)."""

from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import Any

from app.campaign import hooks
from app.channels.catalog import catalog
from app.composer.export import ListingPackService
from app.composer.hook_impl import ComposerDeps, ComposerHookImpl
from app.composer.repository import ComposerRepository

logger = logging.getLogger(__name__)


@dataclass
class ComposerSlice:
    hook: ComposerHookImpl
    listing_pack: ListingPackService
    repo: ComposerRepository


def _preflight() -> Any:
    try:
        from app.channels.checks import evaluate
    except ImportError:  # pragma: no cover - the channels slice ships with 009
        return None
    return evaluate


def build_composer(services: Any) -> ComposerSlice | None:
    repo_backend = getattr(services, "campaign_repo", None)
    blob = getattr(services, "composer_storage", None)
    if repo_backend is None or blob is None:
        logger.warning("composer storage or campaign repository missing; Composer not installed")
        return None
    repo = ComposerRepository(repo_backend)
    cat = catalog()
    hook = ComposerHookImpl(
        ComposerDeps(
            repo=repo,
            storage=blob,
            candidates=getattr(services, "campaign_storage", None),
            brand=getattr(services, "brand", None),
            library=getattr(services, "library", None),
            content_safety=getattr(services, "content_safety", None),
            audit=getattr(services, "audit", None),
            catalog=cat,
            preflight=_preflight(),
        )
    )
    hooks.register("composer", hook)
    listing = ListingPackService(
        repo=repo,
        storage=blob,
        runs=services.run_repo,
        audit=getattr(services, "audit", None),
        catalog=cat,
    )
    return ComposerSlice(hook=hook, listing_pack=listing, repo=repo)
