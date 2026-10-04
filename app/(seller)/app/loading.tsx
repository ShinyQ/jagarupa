import { getTranslations } from "next-intl/server";

import { LoaderCircle } from "lucide-react";

import { StatePanel } from "@/components/public/state-page";

export default async function SellerLoading() {
  const t = await getTranslations("common");
  return (
    <StatePanel
      role="status"
      aria-live="polite"
      tone="brand"
      className="px-4 py-16"
      visual={<LoaderCircle className="motion-safe:animate-spin" />}
    >
      <p>{t("loading")}</p>
    </StatePanel>
  );
}
