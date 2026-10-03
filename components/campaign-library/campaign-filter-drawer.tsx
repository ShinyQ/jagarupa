"use client";

import { useState } from "react";

import { useTranslations } from "next-intl";

import { Button } from "@/components/ui/button";
import {
  Drawer,
  DrawerBody,
  DrawerContent,
  DrawerFooter,
  DrawerHeader,
  DrawerTitle,
} from "@/components/ui/drawer";
import type {
  CampaignFilterOptions,
  CampaignFilters,
} from "@/lib/campaign-library/filters";

import { clearedFilters, datesInvalid, FilterFields } from "./campaign-filters";

/** Filter sheet for phones, loaded on first open to keep the seller first-load budget. */
export default function CampaignFilterDrawer({
  filters,
  options,
  onApply,
  onClose,
}: {
  filters: CampaignFilters;
  options: CampaignFilterOptions;
  onApply: (next: CampaignFilters) => void;
  onClose: () => void;
}) {
  const t = useTranslations("campaignLibrary.filters");
  const tc = useTranslations("common");
  const [draft, setDraft] = useState<CampaignFilters>(filters);

  return (
    <Drawer open onOpenChange={(open) => (open ? undefined : onClose())}>
      <DrawerContent size="sm" aria-describedby={undefined}>
        <DrawerHeader closeLabel={tc("back")}>
          <DrawerTitle>{t("title")}</DrawerTitle>
        </DrawerHeader>
        <DrawerBody>
          <FilterFields
            draft={draft}
            onChange={setDraft}
            options={options}
            layout="stack"
          />
        </DrawerBody>
        <DrawerFooter>
          <Button
            type="button"
            variant="primary"
            size="lg"
            className="min-h-11 flex-1"
            disabled={datesInvalid(draft)}
            onClick={() => onApply(draft)}
          >
            {t("apply")}
          </Button>
          <Button
            type="button"
            variant="outline"
            size="lg"
            className="min-h-11 flex-1"
            onClick={() => onApply(clearedFilters(filters))}
          >
            {t("clear")}
          </Button>
        </DrawerFooter>
      </DrawerContent>
    </Drawer>
  );
}
