import { Skeleton } from "@/components/ui/skeleton";

/** Placeholder while a kit section is still being prepared (live fill, FR-009). */
export function SectionSkeleton({ label }: { label: string }) {
  return (
    <div role="status" aria-live="polite" className="flex flex-col gap-2">
      <span className="sr-only">{label}</span>
      <Skeleton className="h-4 w-2/3" />
      <Skeleton className="h-4 w-1/2" />
      <Skeleton className="h-16 w-full rounded-md" />
    </div>
  );
}
