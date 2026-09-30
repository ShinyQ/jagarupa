"use client";

import { useFormatter, useTranslations } from "next-intl";

import { useRulesText } from "@/components/rules/use-rules-text";
import { MessageBar } from "@/components/ui/message-bar";
import { Switch } from "@/components/ui/switch";
import type { PrecheckFinding, ProductOption, RegistrationDisplay } from "@/lib/types/campaign";

import { ChoiceChips } from "./form-bits";

const DATE_ONLY = /^\d{4}-\d{2}-\d{2}/;

/** Certificate status on today's date; older api answers only send `halalDisplayAllowed`. */
function halalStatusOf(product: ProductOption | null): "valid" | "expiring" | "expired" | "none" {
  if (!product) return "none";
  if (product.halalStatus) return product.halalStatus;
  return product.halalDisplayAllowed ? "valid" : "none";
}

/**
 * Halal and registration display (FR-004): only what is on file for the
 * product can be shown, nothing is typed. Plus "Pakai foto toko saya".
 * 008 (FR-059 to FR-061, T051): the halal toggle exists only for a `valid` or
 * `expiring` certificate, an expiring certificate shows a renewal reminder,
 * and `HAL-05` (mandatory halal from 18 Oct 2026) shows a notice banner.
 */
export function RegulatedToggles({
  product,
  showHalalMark,
  showRegistration,
  useStorePhotos,
  onChange,
  visible,
  findings = [],
  disabled = false,
}: {
  product: ProductOption | null;
  showHalalMark: boolean;
  showRegistration: RegistrationDisplay;
  useStorePhotos: boolean;
  onChange: (patch: {
    showHalalMark?: boolean;
    showRegistration?: RegistrationDisplay;
    useStorePhotos?: boolean;
  }) => void;
  visible: (field: string) => boolean;
  /** Current pre-check findings; `HAL-05` and the `HAL-01` expiry reminder are shown here. */
  findings?: PrecheckFinding[];
  disabled?: boolean;
}) {
  const t = useTranslations("studio.regulated");
  const format = useFormatter();
  const { explanation } = useRulesText();
  const halalStatus = halalStatusOf(product);
  const halalAllowed = halalStatus === "valid" || halalStatus === "expiring";
  const registrations = product?.registrations ?? [];
  const mandatory = findings.find((f) => f.ruleId === "HAL-05") ?? null;
  const expiryInfo =
    findings.find((f) => f.ruleId === "HAL-01" && f.severity === "INFO") ?? null;
  const validUntil = product?.halalValidUntil && DATE_ONLY.test(product.halalValidUntil)
    ? product.halalValidUntil.slice(0, 10)
    : null;
  const expiringText =
    halalStatus !== "expiring"
      ? null
      : validUntil
        ? t("halalExpiring", {
            date: format.dateTime(new Date(`${validUntil}T00:00:00+07:00`), {
              day: "numeric",
              month: "long",
              year: "numeric",
              timeZone: "Asia/Jakarta",
            }),
          })
        : t("halalExpiringSoon");

  return (
    <div className="flex flex-col gap-4">
      {visible("showHalalMark") ? (
        <div className="flex flex-col gap-1">
          {halalAllowed ? (
            <Switch
              className="min-h-11"
              label={t("halal")}
              checked={showHalalMark}
              disabled={disabled}
              onChange={(e) => onChange({ showHalalMark: e.target.checked })}
            />
          ) : (
            <p className="text-body font-semibold text-neutral-fg1">{t("halal")}</p>
          )}
          <p className="text-caption text-neutral-fg3">
            {halalAllowed ? t("halalHint") : t("halalDisabled")}
          </p>
          {expiryInfo ? (
            <MessageBar intent="warning">{explanation(expiryInfo)}</MessageBar>
          ) : expiringText ? (
            <MessageBar intent="warning">{expiringText}</MessageBar>
          ) : null}
        </div>
      ) : null}
      {mandatory ? (
        <MessageBar
          intent={mandatory.severity === "MAJOR" ? "warning" : "info"}
          title={t("halalMandatoryTitle")}
          layout="multiline"
        >
          {mandatory.explanation ? explanation(mandatory) : t("halalMandatoryBody")}
        </MessageBar>
      ) : null}
      {visible("showRegistration") ? (
        <div className="flex flex-col gap-2">
          <p className="text-body font-semibold text-neutral-fg1">{t("registration")}</p>
          {registrations.length > 0 ? (
            <ChoiceChips
              name="showRegistration"
              label={t("registration")}
              value={registrations.includes(showRegistration as never) ? showRegistration : "none"}
              disabled={disabled}
              onChange={(value) => onChange({ showRegistration: value as RegistrationDisplay })}
              choices={[
                { value: "none", label: t("registrationNone") },
                ...registrations.map((type) => ({ value: type, label: t(`types.${type}`) })),
              ]}
            />
          ) : (
            <p className="text-caption text-neutral-fg3">{t("registrationEmpty")}</p>
          )}
        </div>
      ) : null}
      {visible("useStorePhotos") ? (
        <div className="flex flex-col gap-1">
          <Switch
            className="min-h-11"
            label={t("storePhotos")}
            checked={useStorePhotos}
            disabled={disabled}
            onChange={(e) => onChange({ useStorePhotos: e.target.checked })}
          />
          <p className="text-caption text-neutral-fg3">{t("storePhotosHint")}</p>
        </div>
      ) : null}
    </div>
  );
}
