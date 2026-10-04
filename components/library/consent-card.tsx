"use client";

import { useState, useTransition } from "react";

import { useRouter } from "next/navigation";

import { Check, Users, X } from "lucide-react";
import { useLocale, useTranslations } from "next-intl";

import { Badge, type BadgeColor } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { ICON_STROKE } from "@/components/ui/icon-stroke";
import { MessageBar } from "@/components/ui/message-bar";
import type { ActionErrorPayload } from "@/lib/actions/action-result";
import { setLibraryAssetConsent } from "@/lib/actions/library/assets.actions";
import type {
  AssetPeople,
  ConsentDecision,
  ConsentStatus,
} from "@/lib/actions/library/library.types";
import { formatDateTime } from "@/lib/i18n/format";
import { DEFAULT_LOCALE, isLocale } from "@/lib/i18n/locale";

import { ActionErrorBar } from "./action-error-bar";

const STATUS_COLOR: Record<ConsentStatus, BadgeColor> = {
  not_applicable: "neutral",
  unknown: "warning",
  granted: "success",
  declined: "danger",
};

/**
 * People and consent (FR-040, FR-041, US5): the owner attests per asset.
 * The attestation text is the `library.consent.attest.v1` message.
 */
export function ConsentCard({
  assetId,
  etag,
  people,
  staffCategory,
  canEdit,
}: {
  assetId: string;
  etag: string;
  people: AssetPeople;
  /** Staff and owner photos need a decision even when no people were counted. */
  staffCategory: boolean;
  canEdit: boolean;
}) {
  const t = useTranslations("library.consent");
  const tb = useTranslations("library.badge");
  const rawLocale = useLocale();
  const locale = isLocale(rawLocale) ? rawLocale : DEFAULT_LOCALE;
  const router = useRouter();
  const [error, setError] = useState<ActionErrorPayload | null>(null);
  const [saved, setSaved] = useState(false);
  const [pending, startTransition] = useTransition();

  const status: ConsentStatus = STATUS_COLOR[people.consent]
    ? people.consent
    : "unknown";
  if (people.count === 0 && !staffCategory && status === "not_applicable") {
    return null;
  }

  function decide(consent: ConsentDecision) {
    setError(null);
    setSaved(false);
    startTransition(async () => {
      const result = await setLibraryAssetConsent(assetId, etag, consent);
      if (!result.ok) {
        setError(result.error);
        return;
      }
      setSaved(true);
      router.refresh();
    });
  }

  return (
    <div className="flex flex-col gap-3">
      <div className="flex flex-wrap items-center gap-2">
        <Users
          aria-hidden
          strokeWidth={ICON_STROKE}
          className="size-5 text-neutral-fg2"
        />
        {people.count > 0 ? (
          <span className="text-body text-neutral-fg1">
            {tb("people", { count: people.count })}
          </span>
        ) : null}
        <Badge appearance="tint" color={STATUS_COLOR[status]}>
          {t(`status.${status}`)}
        </Badge>
      </div>
      <p className="text-body text-neutral-fg1">
        {people.count > 0 ? t("question") : t("staffQuestion")}
      </p>
      <p className="rounded-md bg-neutral-bg3 p-3 text-caption text-neutral-fg2">
        {t("attest.v1")}
      </p>
      {status === "unknown" ? (
        <p className="text-caption text-neutral-fg2">{t("excluded")}</p>
      ) : null}
      {status === "declined" ? (
        <p className="text-caption text-neutral-fg2">{t("declinedNote")}</p>
      ) : null}
      {people.consentAt ? (
        <p className="text-caption text-neutral-fg3">
          {t("recorded", {
            by: people.consentBy ?? "",
            time: formatDateTime(people.consentAt, locale),
          })}
        </p>
      ) : null}
      {canEdit ? (
        <div className="flex flex-wrap gap-2">
          <Button
            type="button"
            variant={status === "granted" ? "outline" : "primary"}
            size="lg"
            className="min-h-11"
            disabled={pending || status === "granted"}
            aria-pressed={status === "granted"}
            onClick={() => decide("granted")}
          >
            <Check aria-hidden />
            {t("yes")}
          </Button>
          <Button
            type="button"
            variant="outline"
            size="lg"
            className="min-h-11"
            disabled={pending || status === "declined"}
            aria-pressed={status === "declined"}
            onClick={() => decide("declined")}
          >
            <X aria-hidden />
            {t("no")}
          </Button>
        </div>
      ) : null}
      <p className="text-caption text-neutral-fg3">{t("noIdentity")}</p>
      {saved ? <MessageBar intent="success">{t("saved")}</MessageBar> : null}
      {error ? <ActionErrorBar error={error} /> : null}
    </div>
  );
}
