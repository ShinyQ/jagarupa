import { PageContainer } from "@/components/layout/page-container";
import { Skeleton } from "@/components/ui/skeleton";

export default function AuthenticatedLoading() {
  return (
    <PageContainer animate={false}>
      <div role="status" aria-live="polite" className="flex flex-col gap-5">
        <span className="sr-only">Loading page</span>

        <div className="flex flex-col gap-3">
          <div className="flex items-center gap-2">
            <Skeleton className="h-3 w-12 rounded-sm" />
            <Skeleton className="h-3 w-2 rounded-sm" />
            <Skeleton className="h-3 w-20 rounded-sm" />
          </div>
          <Skeleton className="h-7 w-56 max-w-[70vw] rounded-sm" />
          <Skeleton className="h-4 w-80 max-w-[80vw] rounded-sm" />
          <div className="flex items-center gap-1 pb-2 hairline-b">
            <Skeleton className="h-8 w-20 rounded-sm" />
            <Skeleton className="h-8 w-24 rounded-sm" />
            <Skeleton className="h-8 w-20 rounded-sm" />
            <Skeleton className="hidden h-8 w-20 rounded-sm sm:block" />
          </div>
        </div>

        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
          {Array.from({ length: 4 }).map((_, i) => (
            <div
              key={i}
              className="rounded-lg border border-border bg-card p-5"
            >
              <Skeleton className="h-3.5 w-24 rounded-sm" />
              <Skeleton className="mt-3 h-8 w-20 rounded-sm" />
              <Skeleton className="mt-3 h-3 w-32 rounded-sm" />
            </div>
          ))}
        </div>

        <div className="rounded-lg border border-border bg-card">
          <div className="flex items-center justify-between gap-4 px-5 py-4 hairline-b">
            <Skeleton className="h-5 w-40 rounded-sm" />
            <Skeleton className="h-8 w-48 max-w-[40vw] rounded-sm" />
          </div>
          <div className="flex h-11 items-center gap-4 px-5 hairline-b">
            <Skeleton className="size-4 rounded-sm" />
            <Skeleton className="h-3 w-24 rounded-sm" />
            <Skeleton className="h-3 w-32 rounded-sm" />
            <Skeleton className="ml-auto h-3 w-16 rounded-sm" />
          </div>
          {Array.from({ length: 6 }).map((_, i) => (
            <div
              key={i}
              className={
                i < 5
                  ? "flex h-11 items-center gap-4 px-5 hairline-b"
                  : "flex h-11 items-center gap-4 px-5"
              }
            >
              <Skeleton className="size-4 rounded-sm" />
              <Skeleton className="h-3.5 w-40 rounded-sm" />
              <Skeleton className="hidden h-3.5 w-48 rounded-sm sm:block" />
              <Skeleton className="ml-auto h-5 w-16 rounded-sm" />
            </div>
          ))}
        </div>
      </div>
    </PageContainer>
  );
}
