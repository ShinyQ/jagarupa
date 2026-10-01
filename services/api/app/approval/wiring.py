"""Approval and audit wiring (feature 010): builds the approval service, the audit viewer and
registers `SaveApprovalHookImpl` with the 006 hook registry (it replaces the default save hook)
when the campaign engine and the approvals container are wired."""

from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import Any

from app.approval.hook_impl import SaveApprovalHookImpl
from app.approval.service import ApprovalDeps, ApprovalService
from app.audit.export import AuditViewer
from app.campaign import hooks

logger = logging.getLogger(__name__)


@dataclass
class ApprovalSlice:
    service: ApprovalService | None
    viewer: AuditViewer


def _library(services: Any) -> Any:
    from app.library.approved import ApprovedLibrary, ApprovedLibraryDeps

    campaign_library = getattr(services, "campaign_library", None)
    composer = getattr(services, "composer", None)
    if campaign_library is None or composer is None:
        return None
    ai = getattr(services, "library_ai", None)
    return ApprovedLibrary(
        ApprovedLibraryDeps(
            campaign_library=campaign_library,
            composer_repo=composer.repo,
            campaign_repo=services.campaign_repo,
            composer_storage=getattr(services, "composer_storage", None),
            candidate_storage=getattr(services, "campaign_storage", None),
            image_embedder=getattr(ai, "image_embedder", None) if ai is not None else None,
        )
    )


def _rules(services: Any) -> Any:
    from app.rules.views import RulesViews

    if getattr(services, "campaign_repo", None) is None:
        return None
    return RulesViews.from_services(services)


def _wire_planner_ports(services: Any, repo: Any) -> None:
    """014: approval state and reminder notifications for plans; revision links of planned runs."""
    from app.approval.planner_ports import (
        ApprovalStatePort,
        PlannerNotifications,
        wrap_revision_resolver,
    )
    from app.planner import ports as planner_ports

    planner_ports.register(
        "approvals", ApprovalStatePort(repo, getattr(services, "campaign_repo", None))
    )
    planner_ports.register("notifications", PlannerNotifications(repo))
    if getattr(services, "campaign_deps", None) is not None:
        from app.runs.kinds.base import get_kind

        try:
            wrap_revision_resolver(get_kind("campaign"), repo)
        except KeyError:
            logger.warning("campaign run kind not registered; revision links not wrapped")


def build_approval(services: Any) -> ApprovalSlice:
    repo = getattr(services, "approval_repo", None)
    campaign_repo = getattr(services, "campaign_repo", None)
    viewer = AuditViewer(services.audit_service, services.audit, repo)
    if repo is None or campaign_repo is None:
        logger.warning("approvals container or campaign repository missing; approval not wired")
        return ApprovalSlice(service=None, viewer=viewer)
    service = ApprovalService(
        ApprovalDeps(
            repo=repo,
            campaign_repo=campaign_repo,
            runs=services.run_repo,
            audit=services.audit_service,
            writer=services.audit,
            users=services.users,
            library_repo=getattr(services, "library_repo", None),
            confirmations=getattr(services, "rule_confirmations", None),
            listener=getattr(services, "campaign_library", None),
            library=_library(services),
            brand_repo=getattr(services, "brand_repo", None),
            rules=_rules(services),
        )
    )
    hooks.register("save_approval", SaveApprovalHookImpl(campaign_repo, service))
    composer = getattr(services, "composer", None)
    listing = getattr(composer, "listing_pack", None) if composer is not None else None
    if listing is not None:
        listing.readiness = service
    _wire_planner_ports(services, repo)
    campaign_deps = getattr(services, "campaign_deps", None)
    if campaign_deps is not None:
        campaign_deps.approvals = service
    reconciler = getattr(services, "library_reconciler", None)
    if reconciler is not None and hasattr(reconciler, "after_tenant"):
        reconciler.after_tenant.append(service.resume_indexing)
    return ApprovalSlice(service=service, viewer=viewer)
