"use server";

import type { ActionResult } from "@/lib/actions/action-result";
import { withActionResult } from "@/lib/actions/middleware.actions";
import { apiJson } from "@/lib/api-client";
import type { PackVersionList } from "@/lib/types/rules";

import { packPath } from "./rules.service";

/** Version history of a pack visible to the tenant, newest first. */
export async function listPackVersions(
  namespace: string,
  name: string,
): Promise<ActionResult<PackVersionList>> {
  return withActionResult(async () =>
    apiJson<PackVersionList>(packPath(namespace, name)),
  );
}
