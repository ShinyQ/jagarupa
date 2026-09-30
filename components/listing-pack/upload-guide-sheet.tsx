"use client";

import { useTranslations } from "next-intl";

import { Button } from "@/components/ui/button";
import {
  Drawer,
  DrawerBody,
  DrawerClose,
  DrawerContent,
  DrawerFooter,
  DrawerHeader,
  DrawerTitle,
} from "@/components/ui/drawer";
import type { PackCard } from "@/lib/types/listing-pack";

import { AdviceLabel } from "./check-status";
import { usePackText } from "./use-pack-text";

/**
 * "Cara upload" sheet: numbered steps from `channels.upload.<channelId>`,
 * the file for the slot, the count limit and the unverified note (FR-052).
 */
export function UploadGuideSheet({
  card,
  open,
  onOpenChange,
}: {
  card: PackCard;
  open: boolean;
  onOpenChange: (open: boolean) => void;
}) {
  const { channelLabel, guide } = usePackText();
  const t = useTranslations("listingPack");
  const content = guide(card.uploadGuideKey);
  if (!content) return null;
  const channel = channelLabel(card);

  return (
    <Drawer open={open} onOpenChange={onOpenChange}>
      <DrawerContent size="md" aria-describedby={undefined}>
        <DrawerHeader closeLabel={t("guide.close")}>
          <DrawerTitle className="whitespace-normal">{t("guide.title", { channel })}</DrawerTitle>
          {content.title ? <p className="text-body text-neutral-fg3">{content.title}</p> : null}
        </DrawerHeader>
        <DrawerBody className="flex flex-col gap-4">
          <ol className="flex flex-col gap-3">
            {content.steps.map((step, index) => (
              <li key={index} className="flex items-start gap-3">
                <span
                  aria-hidden
                  className="flex size-6 shrink-0 items-center justify-center rounded-full border border-primary text-caption font-semibold text-brand-foreground tabular-nums"
                >
                  {index + 1}
                </span>
                <p className="text-body text-neutral-fg1">{step}</p>
              </li>
            ))}
          </ol>
          {card.fileName || card.maxCount ? (
            <ul className="flex flex-col gap-1 rounded-md border border-neutral-stroke2 p-3 text-caption text-neutral-fg2">
              {card.fileName ? <li className="font-mono">{t("guide.file", { fileName: card.fileName })}</li> : null}
              {card.maxCount ? <li>{t("facts.maxCount", { count: card.maxCount })}</li> : null}
            </ul>
          ) : null}
          {!card.packVerified ? <AdviceLabel /> : null}
        </DrawerBody>
        <DrawerFooter>
          <DrawerClose asChild>
            <Button type="button" variant="outline" className="min-h-11 md:min-h-8">
              {t("guide.close")}
            </Button>
          </DrawerClose>
        </DrawerFooter>
      </DrawerContent>
    </Drawer>
  );
}
