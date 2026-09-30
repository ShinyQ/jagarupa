import { PLANNER_HREF } from "@/lib/nav/seller-menu";

/** Planner routes (014); kept out of the seller nav module so other pages stay lean. */
export const PLANNER_NEW_HREF = `${PLANNER_HREF}/new`;
export const PLANNER_SETTINGS_HREF = `${PLANNER_HREF}/settings`;
export const PLANNER_MOMENTS_HREF = `${PLANNER_HREF}/moments`;

/** Plan detail page. */
export function plannerPlanHref(planId: string): string {
  return `${PLANNER_HREF}/${encodeURIComponent(planId)}`;
}
