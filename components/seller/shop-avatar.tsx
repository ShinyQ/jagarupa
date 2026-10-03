import { cn } from "@/lib/utils";

/** Up to two initials from the shop name ("Toko Sari Rasa" -> "TS"). */
export function shopInitials(name: string): string {
  const words = name
    .trim()
    .split(/\s+/)
    .map((word) => word.replace(/[^\p{L}\p{N}]/gu, ""))
    .filter(Boolean);
  if (words.length === 0) return "?";
  if (words.length === 1) return words[0].slice(0, 2).toLocaleUpperCase();
  return (words[0][0] + words[1][0]).toLocaleUpperCase();
}

/** Round clay avatar with the shop initials. Decorative: callers name the control. */
export function ShopAvatar({
  name,
  className,
}: {
  name: string;
  className?: string;
}) {
  return (
    <span
      aria-hidden
      className={cn(
        "inline-flex size-9 shrink-0 items-center justify-center rounded-full bg-clay-100 text-caption font-bold text-clay-800 select-none",
        className,
      )}
    >
      {shopInitials(name)}
    </span>
  );
}
