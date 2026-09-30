"""Versioned voice consent (T020, FR-038 to FR-040, data-model section 3)."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from app.core.errors import JrError
from app.core.ids import iso

if TYPE_CHECKING:
    from app.tenancy.audit import AuditWriter
    from app.tenancy.context import TenantContext
    from app.voice.config import VoiceConfig
    from app.voice.repository import VoiceRepository


class VoiceConsentService:
    def __init__(self, config: VoiceConfig, repo: VoiceRepository, audit: AuditWriter) -> None:
        self.config = config
        self.repo = repo
        self.audit = audit

    async def state(self, ctx: TenantContext) -> dict[str, Any]:
        doc = await self.repo.get_consent(ctx)
        current = self.config.consent_version
        accepted_version = ""
        withdrawn = False
        if doc:
            withdrawn = bool(doc.get("withdrawnAt"))
            accepted_version = "" if withdrawn else str(doc.get("version") or "")
        return {
            "currentVersion": current,
            "accepted": accepted_version == current,
            "acceptedVersion": accepted_version,
            "withdrawn": withdrawn,
        }

    async def require(self, ctx: TenantContext) -> None:
        if not (await self.state(ctx))["accepted"]:
            raise JrError(
                "VOICE_CONSENT_REQUIRED",
                details={"currentVersion": self.config.consent_version},
            )

    async def accept(self, ctx: TenantContext, version: str, language: str) -> None:
        if version != self.config.consent_version:
            raise JrError(
                "VOICE_CONSENT_VERSION",
                details={"currentVersion": self.config.consent_version},
            )
        now = iso()
        doc = await self.repo.get_consent(ctx) or {"history": []}
        history = list(doc.get("history") or [])[-49:]
        history.append({"version": version, "action": "granted", "at": now})
        await self.repo.put_consent(
            ctx,
            {
                **doc,
                "version": version,
                "language": language,
                "grantedAt": now,
                "withdrawnAt": None,
                "history": history,
            },
        )
        await self.audit.record(
            ctx,
            "voice.consent_granted",
            target=f"voice_consent:{version}",
            after={"consentVersion": version, "language": language},
        )

    async def withdraw(self, ctx: TenantContext) -> int:
        """Withdraw consent and delete the caller's drafts; returns the number deleted."""
        now = iso()
        doc = await self.repo.get_consent(ctx) or {"history": [], "version": ""}
        history = list(doc.get("history") or [])[-49:]
        history.append({"version": doc.get("version") or "", "action": "withdrawn", "at": now})
        await self.repo.put_consent(ctx, {**doc, "withdrawnAt": now, "history": history})
        deleted = 0
        for draft in await self.repo.list_for_user(ctx):
            await self.repo.delete(ctx, draft["id"])
            deleted += 1
        await self.audit.record(
            ctx,
            "voice.consent_withdrawn",
            target=f"voice_consent:{doc.get('version') or ''}",
            after={"consentVersion": doc.get("version") or "", "draftsDeleted": deleted},
        )
        return deleted
