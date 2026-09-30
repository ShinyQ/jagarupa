import "server-only";

/**
 * Platform operations allowlist (013 FR-005): comma separated Entra object
 * ids or JagaRupa user ids in `PLATFORM_OPS_ALLOWLIST`. Checked only at
 * Entra ID sign-in; demo sign-in never calls it. The api keeps its own copy
 * of the list and re-checks every operator request.
 */
function allowlist(): Set<string> {
  return new Set(
    (process.env.PLATFORM_OPS_ALLOWLIST ?? "")
      .split(",")
      .map((entry) => entry.trim().toLowerCase())
      .filter(Boolean),
  );
}

export function isPlatformOperator(identity: {
  objectId: string | null;
  userId: string;
}): boolean {
  const list = allowlist();
  if (list.size === 0) return false;
  return [identity.objectId, identity.userId].some(
    (id) => typeof id === "string" && list.has(id.trim().toLowerCase()),
  );
}
