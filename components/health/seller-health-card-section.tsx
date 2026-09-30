import { getSellerHealthCard } from "@/lib/actions/health/get-seller-card";

import { SellerHealthCard } from "./seller-health-card";

/** Server loader for the home card; mount inside Suspense so the home never waits. */
export async function SellerHealthCardSection() {
  const initial = await getSellerHealthCard("month");
  return <SellerHealthCard initial={initial} />;
}
