"use client";

import { useTranslations } from "next-intl";

import { Check } from "lucide-react";

import { Button } from "@/components/ui/button";
import { MessageBar } from "@/components/ui/message-bar";
import type { CampaignBrief } from "@/lib/types/campaign";
import type { FieldState, VoiceBrief, VoiceFieldName } from "@/lib/types/voice";

/** Text form of a proposed value for the "Ganti jadi" suggestion. */
export function proposedText(field: VoiceFieldName, brief: Partial<CampaignBrief>): string {
  const promo = brief.promo;
  const value: unknown = {
    product: brief.productSkuClusterId,
    goal: brief.goal,
    occasion: brief.occasion,
    occasionLabel: undefined,
    promoType: promo?.type,
    percent: promo?.percent,
    normalPriceIdr: promo?.normalPriceIdr ?? brief.priceIdr,
    promoPriceIdr: promo?.promoPriceIdr,
    startDate: promo?.startDate,
    endDate: promo?.endDate,
    promoHeadline: promo?.headline,
    keyMessage: brief.keyMessage,
    channels: brief.channels?.join(", "),
    facts: brief.facts?.join(", "),
    claims: brief.claims?.join(", "),
    useStorePhotos: brief.useStorePhotos,
    languages: brief.languages?.join(", "),
    showHalalMark: brief.showHalalMark,
    showRegistration: brief.showRegistration,
    presetId: brief.presetId,
    imageEngine: brief.imageEngine,
  }[field];
  return value === undefined || value === null ? "" : String(value);
}

function FieldRow({
  state,
  brief,
  onConfirm,
  onApplySuggestion,
}: {
  state: FieldState;
  brief: Partial<CampaignBrief>;
  onConfirm: (field: VoiceFieldName) => void;
  onApplySuggestion: (field: VoiceFieldName) => void;
}) {
  const t = useTranslations("voice.fields");
  const done = state.confirmed === "confirmed" || state.confirmed === "edited";
  const value = proposedText(state.field, brief);
  return (
    <li className="flex flex-col gap-1 rounded-sm border border-status-warning-border bg-status-warning-bg px-2.5 py-2 text-caption text-status-warning-fg">
      <p className="flex flex-wrap items-center gap-x-2">
        <span className="font-semibold text-neutral-fg1">{t(`names.${state.field}`)}</span>
        <span>{t(`reasons.${state.highlightReason}`)}</span>
      </p>
      {state.quote ? <p className="text-neutral-fg2">{t("quote", { quote: state.quote })}</p> : null}
      {state.suggestion && value ? (
        <Button size="sm" variant="outline" className="self-start" onClick={() => onApplySuggestion(state.field)}>
          {t("replaceWith", { value })}
        </Button>
      ) : null}
      {done ? (
        <p className="flex items-center gap-1 text-neutral-fg2">
          <Check className="size-3.5" aria-hidden />
          {t(state.confirmed === "edited" ? "edited" : "confirmed")}
        </p>
      ) : (
        <Button size="sm" className="min-h-9 self-start" onClick={() => onConfirm(state.field)}>
          {t("confirm")}
        </Button>
      )}
    </li>
  );
}

/**
 * Highlighted fields to confirm ("Cek lagi"), typed values the voice would
 * change ("Ganti jadi ...?"), product candidates and requests that cannot be
 * used (FR-026, FR-030 to FR-034).
 */
export function FieldChecks({
  draft,
  onConfirm,
  onApplySuggestion,
  onChooseProduct,
}: {
  draft: VoiceBrief;
  onConfirm: (field: VoiceFieldName) => void;
  onApplySuggestion: (field: VoiceFieldName) => void;
  onChooseProduct: (skuClusterId: string) => void;
}) {
  const t = useTranslations("voice.fields");
  const tNot = useTranslations("voice");
  const mapping = draft.mapping;
  if (!mapping) return null;
  const brief = mapping.proposedBrief;
  const rows = mapping.fieldStates.filter((s) => s.highlight || s.suggestion);
  const product = mapping.fieldStates.find((s) => s.field === "product");
  const choose = product && product.highlight && mapping.productCandidates.length > 0 && !brief.productSkuClusterId;
  const fromSettings = mapping.fieldStates.filter((s) => s.status === "from_settings" && s.field !== "imageEngine");

  return (
    <div className="flex flex-col gap-3">
      {mapping.degraded ? <MessageBar intent="info">{t("degraded")}</MessageBar> : null}
      {choose ? (
        <div className="flex flex-col gap-1.5">
          <p className="text-body font-semibold text-neutral-fg1">{t("chooseProduct")}</p>
          <div className="flex flex-wrap gap-2">
            {mapping.productCandidates.map((c) => (
              <Button key={c.skuClusterId} size="sm" variant="outline" className="min-h-9" onClick={() => onChooseProduct(c.skuClusterId)}>
                {c.name}
                {!c.cutoutReady ? ` (${t("notReady")})` : ""}
              </Button>
            ))}
          </div>
        </div>
      ) : null}
      {product && product.status === "missing" ? (
        <MessageBar intent="warning">{t("productMissing")}</MessageBar>
      ) : null}
      {rows.length > 0 ? (
        <ul className="flex flex-col gap-1.5" aria-label={t("checkTitle")}>
          {rows.map((state) => (
            <FieldRow key={state.field} state={state} brief={brief} onConfirm={onConfirm} onApplySuggestion={onApplySuggestion} />
          ))}
        </ul>
      ) : null}
      {fromSettings.length > 0 ? (
        <p className="text-caption text-neutral-fg3">
          {t("fromSettings", { fields: fromSettings.map((s) => t(`names.${s.field}`)).join(", ") })}
        </p>
      ) : null}
      {mapping.notUsable.length > 0 ? (
        <div className="flex flex-col gap-1">
          <p className="text-body font-semibold text-neutral-fg1">{tNot("notUsable.title")}</p>
          <ul className="flex flex-col gap-1 text-caption text-neutral-fg2">
            {mapping.notUsable.map((item, i) => (
              <li key={`${item.kind}-${i}`}>
                {item.quote ? <span className="font-semibold">{`"${item.quote}": `}</span> : null}
                {tNot.has(item.reasonKey.replace(/^voice\./, "")) ? tNot(item.reasonKey.replace(/^voice\./, "")) : tNot("notUsable.other")}
              </li>
            ))}
          </ul>
        </div>
      ) : null}
    </div>
  );
}
