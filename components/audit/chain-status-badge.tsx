"use client";

import { useState, useTransition } from "react";

import { ShieldCheck } from "lucide-react";
import { useLocale, useTranslations } from "next-intl";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { MessageBar } from "@/components/ui/message-bar";
import type {
  ActionErrorPayload,
  ActionResult,
} from "@/lib/actions/action-result";
import { verifyAuditChain } from "@/lib/actions/audit/audit.actions";
import { localizeError } from "@/lib/i18n/error-message";
import { formatDateTime, formatNumber } from "@/lib/i18n/format";
import { DEFAULT_LOCALE, isLocale } from "@/lib/i18n/locale";
import type {
  AuditChainVerify,
  ChainBreakKind,
  ChainMode,
} from "@/lib/types/audit";

export type ChainBadgeStatus = "intact" | "broken" | "unverified";

/**
 * Chain status (010 US6, T063): "Rantai utuh", "Rantai rusak" or not yet
 * verified; a broken chain shows the banner with the first broken position.
 */
export function ChainStatusBadge({
  status,
  firstBreakSeq,
  breakKind,
}: {
  status: ChainBadgeStatus;
  firstBreakSeq?: number | null;
  breakKind?: ChainBreakKind | null;
}) {
  const t = useTranslations("audit.chain");
  return (
    <div className="flex flex-col gap-2">
      <Badge
        appearance="tint"
        color={
          status === "intact"
            ? "success"
            : status === "broken"
              ? "danger"
              : "neutral"
        }
        dot
        className="self-start"
        data-testid="chain-status"
      >
        {t(status)}
      </Badge>
      {status === "broken" ? (
        <MessageBar intent="error" data-testid="chain-broken-banner">
          {t("brokenBanner", {
            seq: firstBreakSeq ?? "",
            kind: breakKind ? t(`kind.${breakKind}`) : "",
          })}
        </MessageBar>
      ) : null}
    </div>
  );
}

export type VerifyChainAction = (
  mode: ChainMode,
) => Promise<ActionResult<AuditChainVerify>>;

/**
 * "Verifikasi rantai": runs a full verification and shows the result. The
 * operator audit page (010 T085) passes its tenant-bound `verifyAction`.
 */
export function ChainVerifyCard({
  initial = null,
  verifyAction = verifyAuditChain,
}: {
  initial?: AuditChainVerify | null;
  verifyAction?: VerifyChainAction;
}) {
  const t = useTranslations("audit.chain");
  const te = useTranslations("errors");
  const rawLocale = useLocale();
  const locale = isLocale(rawLocale) ? rawLocale : DEFAULT_LOCALE;
  const [result, setResult] = useState<AuditChainVerify | null>(initial);
  const [error, setError] = useState<ActionErrorPayload | null>(null);
  const [pending, startTransition] = useTransition();

  function verify() {
    setError(null);
    startTransition(async () => {
      const verified = await verifyAction("full");
      if (verified.ok) setResult(verified.data);
      else setError(verified.error);
    });
  }

  return (
    <section
      aria-label={t("title")}
      className="flex flex-col gap-3 rounded-lg border border-neutral-stroke2 bg-card p-4 md:p-5"
    >
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h2 className="text-subtitle text-neutral-fg1">{t("title")}</h2>
        <Button
          type="button"
          variant="outline"
          disabled={pending}
          onClick={verify}
        >
          <ShieldCheck aria-hidden />
          {pending ? t("verifying") : t("verify")}
        </Button>
      </div>
      <ChainStatusBadge
        status={result ? result.status : "unverified"}
        firstBreakSeq={result?.firstBreakSeq}
        breakKind={result?.breakKind}
      />
      {result ? (
        <dl className="grid gap-1 rounded-md bg-neutral-bg3 p-3 text-caption text-neutral-fg2 sm:grid-cols-[auto_1fr] sm:gap-x-4">
          <dt>{t("checkedLabel")}</dt>
          <dd className="text-neutral-fg1 tabular-nums">
            {t("checked", {
              count: formatNumber(result.entriesChecked, locale),
            })}
          </dd>
          <dt>{t("headHash")}</dt>
          <dd className="font-mono break-all text-neutral-fg1">
            {result.headHash}
          </dd>
          <dt>{t("verifiedAt")}</dt>
          <dd className="text-neutral-fg1 tabular-nums">
            {formatDateTime(result.verifiedAt, locale)}
          </dd>
        </dl>
      ) : null}
      {error ? (
        <MessageBar intent="error">{localizeError(te, error)}</MessageBar>
      ) : null}
    </section>
  );
}
