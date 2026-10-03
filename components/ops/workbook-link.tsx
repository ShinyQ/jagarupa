import { useTranslations } from "next-intl";

import { ExternalLink } from "lucide-react";

import { buttonVariants } from "@/components/ui/button";

/** Link to the App Insights workbook `wb-jr-dev` (FR-047); "belum tersedia" without a URL. */
export function WorkbookLink({ url }: { url: string | null }) {
  const t = useTranslations("ops.workbook");
  if (!url) {
    return (
      <span className="inline-flex h-11 items-center rounded-md bg-neutral-bg3 px-3 text-caption text-neutral-fg3">
        {t("unavailable")}
      </span>
    );
  }
  return (
    <a
      href={url}
      target="_blank"
      rel="noreferrer"
      className={buttonVariants({ variant: "outline" })}
    >
      <ExternalLink aria-hidden />
      {t("open")}
    </a>
  );
}
