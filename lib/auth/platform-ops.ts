import "server-only";

/**
 * Platform operations allowlist (013 FR-005): comma separated JagaRupa user
 * ids (`u-...`) in `PLATFORM_OPS_ALLOWLIST`, matched exactly like the api
 * re-check (the api never sees the Entra object id). Checked only at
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

export function isPlatformOperator(identity: { userId: string }): boolean {
  const list = allowlist();
  return list.size > 0 && list.has(identity.userId.trim().toLowerCase());
}
