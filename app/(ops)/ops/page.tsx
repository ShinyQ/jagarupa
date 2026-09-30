import { redirect } from "next/navigation";

import { OPS_HEALTH_HREF } from "@/lib/nav/ops-menu";

export default function OpsIndexPage() {
  redirect(OPS_HEALTH_HREF);
}
