"use client";

import { useTranslations } from "next-intl";

import { Globe } from "lucide-react";

import { Button } from "@/components/ui/button";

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
      className="flex gap-3 rounded-lg border border-neutral-stroke2 bg-neutral-bg2 p-4"
    >
      <Globe aria-hidden strokeWidth={1.5} className="mt-0.5 size-5 shrink-0 text-neutral-fg2" />
      <div className="flex flex-col gap-2">
        <h2 id="kit-disclosure" className="text-body font-semibold text-neutral-fg1">
          {t("title")}
        </h2>
        <p className="text-body text-neutral-fg1">{t("body")}</p>
        {requireAck && !acknowledged ? (
          <Button
            type="button"
            variant="outline"
            className="min-h-11 self-start"
            onClick={onAcknowledge}
          >
            {t("ack")}
          </Button>
        ) : null}
      </div>
    </section>
  );
}
