import { getTranslations } from "next-intl/server";

import { LoadingState } from "@/components/ui/loading-state";

export default async function SellerLoading() {
  const t = await getTranslations("common");
  return <LoadingState label={t("loading")} />;
}
