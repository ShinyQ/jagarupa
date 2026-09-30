import { useTranslations } from "next-intl";

import type { PaginationLabels } from "@/components/data/pagination-bar";

/** Localized PaginationBar labels for the health tables. */
export function usePaginationLabels(): PaginationLabels {
  const t = useTranslations("health.pagination");
  return {
    range: (from, to, total) => t("range", { from, to, total }),
    page: (page, pages) => t("page", { page, pages }),
    previous: t("previous"),
    next: t("next"),
  };
}
