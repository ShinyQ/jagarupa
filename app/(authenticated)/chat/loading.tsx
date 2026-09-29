import { Skeleton } from "@/components/ui/skeleton";

// Chat-shaped placeholder so the layout does not jump when the shell mounts.
export default function ChatLoading() {
  return (
    <div
      role="status"
      aria-live="polite"
      className="flex h-[calc(100dvh-3rem)] min-h-0 w-full"
    >
      <span className="sr-only">Loading chat</span>
      <div className="hidden w-72 shrink-0 flex-col gap-3 border-r border-neutral-stroke2 bg-card p-3 lg:flex">
        <Skeleton className="h-8 w-full rounded-md" />
        <Skeleton className="h-8 w-full rounded-md" />
        <div className="mt-2 flex flex-col gap-2">
          {Array.from({ length: 7 }).map((_, i) => (
            <Skeleton key={i} className="h-11 w-full rounded-md" />
          ))}
        </div>
      </div>
      <div className="flex min-w-0 flex-1 flex-col bg-canvas">
        <div className="flex h-12 items-center justify-between gap-3 border-b border-neutral-stroke2 bg-card px-4">
          <Skeleton className="h-8 w-64 rounded-md" />
          <Skeleton className="h-8 w-28 rounded-md" />
        </div>
        <div className="mx-auto flex w-full max-w-3xl flex-1 flex-col items-center justify-center gap-4 px-4">
          <Skeleton className="size-12 rounded-lg" />
          <Skeleton className="h-6 w-64 max-w-[70vw]" />
          <Skeleton className="h-4 w-80 max-w-[80vw]" />
        </div>
        <div className="mx-auto w-full max-w-3xl px-4 pb-6">
          <Skeleton className="h-28 w-full rounded-lg" />
        </div>
      </div>
    </div>
  );
}
