"use client";

import { useTranslations } from "next-intl";

import { Switch } from "@/components/ui/switch";
import type { ProductOption, RegistrationDisplay } from "@/lib/types/campaign";

import { ChoiceChips } from "./form-bits";

/**
 * Halal and registration display (FR-004): only what is on file for the
 * product can be shown, nothing is typed. Plus "Pakai foto toko saya".
 */
export function RegulatedToggles({
  product,
  showHalalMark,
  showRegistration,
  useStorePhotos,
  onChange,
  visible,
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
  disabled?: boolean;
}) {
  const t = useTranslations("studio.regulated");
  const halalAllowed = !!product?.halalDisplayAllowed;
  const registrations = product?.registrations ?? [];

  return (
    <div className="flex flex-col gap-4">
      {visible("showHalalMark") ? (
        <div className="flex flex-col gap-1">
          <Switch
            className="min-h-11"
            label={t("halal")}
            checked={halalAllowed && showHalalMark}
            disabled={disabled || !halalAllowed}
            onChange={(e) => onChange({ showHalalMark: e.target.checked })}
          />
          <p className="text-caption text-neutral-fg3">
            {halalAllowed ? t("halalHint") : t("halalDisabled")}
          </p>
        </div>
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
