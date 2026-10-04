"use client";

import { useTranslations } from "next-intl";

import { Check, Globe } from "lucide-react";

import { Button } from "@/components/ui/button";
import { ICON_STROKE } from "@/components/ui/icon-stroke";

/**
 * Cross-border processing disclosure shown before the first kit run (FR-056):
 * AI in East US 2, records and files in Indonesia Central.
 */
export function ProcessingDisclosure({
  requireAck,
  acknowledged,
  onAcknowledge,
}: {
  requireAck: boolean;
  acknowledged: boolean;
  onAcknowledge: () => void;
}) {
  const t = useTranslations("brand.disclosure");
  return (
    <section
      aria-labelledby="kit-disclosure"
      className="flex gap-3 rounded-lg bg-status-info-bg p-4"
    >
      <Globe
        aria-hidden
        strokeWidth={ICON_STROKE}
        className="mt-0.5 size-5 shrink-0 text-status-info-fg"
      />
      <div className="flex min-w-0 flex-col gap-2">
        <h2 id="kit-disclosure" className="text-subtitle text-neutral-fg1">
          {t("title")}
        </h2>
        <p className="text-body text-neutral-fg1">{t("body")}</p>
        {requireAck && !acknowledged ? (
          <Button
            type="button"
            variant="outline"
            className="self-start"
            onClick={onAcknowledge}
          >
            <Check aria-hidden />
            {t("ack")}
          </Button>
        ) : null}
      </div>
    </section>
  );
}
