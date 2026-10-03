import Link from "next/link";

import { GalleryVerticalEnd } from "lucide-react";
import { useTranslations } from "next-intl";

import { buttonVariants } from "@/components/ui/button";
import { EmptyState } from "@/components/ui/empty-state";
import { STUDIO_HREF } from "@/lib/nav/seller-menu";

/** No approved campaign yet (US3 scenario 4): one action to the Studio. */
export function CampaignsEmptyState({ canCreate }: { canCreate: boolean }) {
  const t = useTranslations("campaignLibrary.empty");
  return (
    <EmptyState
      icon={GalleryVerticalEnd}
      title={t("title")}
      description={t("body")}
      className="rounded-lg border border-neutral-stroke2 bg-card"
      action={
        canCreate ? (
          <Link
            href={STUDIO_HREF}
            className={buttonVariants({ variant: "primary", size: "lg" })}
          >
            {t("action")}
          </Link>
        ) : undefined
      }
    />
  );
}
