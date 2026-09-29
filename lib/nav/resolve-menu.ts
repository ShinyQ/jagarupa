import type { NavItem } from "@/lib/types/nav";
import type { SessionUser } from "@/lib/types/session";

/**
 * Apply RBAC / feature flags to navigation (baseline §3.3).
 * `NavAccessRule.scope` maps to `SessionUser.roles[].groupId`.
 */
export function resolveMenuForSession(
  items: NavItem[],
  user: SessionUser | null,
): NavItem[] {
  return items.filter((item) => {
    if (item.enabled === false) return false;

    // Any-of-roles gate (role only, ignores scope).
    if (item.requiredAnyRole?.length) {
      if (!user?.roles?.length) return false;
      const held = new Set(user.roles.map((r) => r.role));
      if (!item.requiredAnyRole.some((role) => held.has(role))) return false;
    }

    const rules = item.requiredAccess;
    if (!rules?.length) return true;
    if (!user?.roles?.length) return false;
    return rules.every((rule) =>
      user.roles!.some((r) => r.role === rule.role && r.groupId === rule.scope),
    );
  });
}
