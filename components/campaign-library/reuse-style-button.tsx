import { useTranslations } from "next-intl";
import Link from "next/link";

import { Palette } from "lucide-react";

import { buttonVariants } from "@/components/ui/button";
import { studioStyleRefHref } from "@/lib/nav/seller-menu";
import { cn } from "@/lib/utils";

/**
 * "Pakai gayanya" (FR-037, US4 scenario 3): opens a new Studio brief with the
 * campaign base image pinned. Rendered only when the api allows reuse.
 */
export function ReuseStyleButton({
  baseAssetId,
  canReuseStyle,
  className,
}: {
  baseAssetId: string;
  canReuseStyle: boolean;
  className?: string;
}) {
  const t = useTranslations("campaignLibrary.reuse");
  if (!canReuseStyle || !baseAssetId) return null;
  return (
    <Link
      href={studioStyleRefHref(baseAssetId)}
      title={t("hint")}
      className={cn(buttonVariants({ variant: "outline" }), "min-h-11", className)}
    >
      <Palette aria-hidden />
      {t("action")}
    </Link>
  );
}
