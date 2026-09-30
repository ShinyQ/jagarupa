"use server";

import type { ActionResult } from "@/lib/actions/action-result";
import { withActionResult } from "@/lib/actions/middleware.actions";
import { apiJson } from "@/lib/api-client";
import type { PackView } from "@/lib/types/rules";

import { assertVersion, packPath } from "./rules.service";

/** One pack version for display (rules, sources, fix hints, verified, effective dates). */
export async function getPackVersion(
  namespace: string,
  name: string,
  version: number,
): Promise<ActionResult<PackView>> {
  return withActionResult(async () => {
    const path = packPath(namespace, name);
    assertVersion(version);
    return apiJson<PackView>(`${path}/${version}`);
  });
}
