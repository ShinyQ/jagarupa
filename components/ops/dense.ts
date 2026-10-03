import { inputClassName } from "@/components/ui/input";
import { cn } from "@/lib/utils";

/**
 * Ops dense mode (design.md 3.2): body 14/20 and 36px table rows with tabular
 * numerals. Pass to `<Table className>`; descendant selectors beat the 48px
 * row height of the shared Table primitive without forking it.
 */
export const denseTable =
  "metric text-[14px] leading-5 [&_td]:h-9 [&_td]:py-1.5 [&_th]:h-9";

/** 44px on touch screens, 32px with a precise pointer (desktop register). */
export const denseTarget = "min-h-11 pointer-fine:min-h-8";

/** Text link inside a dense row or toolbar. */
export const denseLink = cn(
  denseTarget,
  "inline-flex items-center gap-1 rounded-sm font-semibold text-brand-foreground underline-offset-2 outline-hidden focus-ring hover:underline",
);

/** Native `<select>` / `<input>` on the shared 44px input surface. */
export const opsField = cn(inputClassName, "py-0");

/** Field label above an `opsField`. */
export const opsLabel = "text-[14px] leading-5 font-semibold text-neutral-fg1";

/** Filter chip in a toolbar row; selected uses the clay tint. */
export function opsChip(selected: boolean) {
  return cn(
    denseTarget,
    "inline-flex items-center gap-1.5 rounded-full border px-3 text-caption font-semibold outline-hidden focus-ring transition-colors duration-150 ease-jr motion-reduce:transition-none",
    selected
      ? "border-transparent bg-brand-subtle text-brand-subtle-foreground"
      : "border-neutral-stroke2 bg-card text-neutral-fg2 hover:bg-subtle-hover hover:text-neutral-fg1",
  );
}
