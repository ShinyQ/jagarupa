import { redirect } from "next/navigation";

import { OPS_HOME_HREF } from "@/lib/nav/ops-menu";

export default function OpsIndexPage() {
  redirect(OPS_HOME_HREF);
}
