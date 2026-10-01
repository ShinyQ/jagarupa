import { useTranslations } from "next-intl";

import { ExternalLink } from "lucide-react";

/** Link to the App Insights workbook `wb-jr-dev` (FR-047); "belum tersedia" without a URL. */
export function WorkbookLink({ url }: { url: string | null }) {
  const t = useTranslations("ops.workbook");
  if (!url) {
    return (
      <span className="inline-flex min-h-11 items-center text-caption text-neutral-fg3">
        {t("unavailable")}
      </span>
    );
  }
  return (
    <a
      href={url}
      target="_blank"
      rel="noreferrer"
      className="inline-flex min-h-11 items-center gap-1 rounded-sm px-2 text-body font-semibold text-brand-foreground outline-hidden focus-ring hover:underline"
    >
      {t("open")}
      <ExternalLink aria-hidden strokeWidth={1.5} className="size-4" />
    </a>
  );
}
