import { cn } from "@/lib/utils";

/** Flat JagaRupa mark: a framed picture on the brand fill (same shape as the PWA icons). */
export function BrandMark({ className }: { className?: string }) {
  return (
    <svg
      viewBox="0 0 32 32"
      aria-hidden
      className={cn("size-8 shrink-0", className)}
    >
      <rect width="32" height="32" rx="6" fill="#037EC5" />
      <rect
        x="8"
        y="8"
        width="16"
        height="16"
        rx="2"
        fill="none"
        stroke="#FFFFFF"
        strokeWidth="2.5"
      />
      <rect x="12" y="15" width="8" height="5" fill="#FFFFFF" />
    </svg>
  );
}
